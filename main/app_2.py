import logging
import os
import traceback
import pika
import yaml
import time
import json
import atexit
import warnings
import threading
import pandas as pd
import multiprocessing
from flask import Flask
from datetime import datetime
from models.pdm import MyHandler
from sqlalchemy.orm import sessionmaker
from rabbitconn import RabbitMQClientCl
from tools import LoggerManager, configData
from multiprocessmanager import MultiProcessManagerCl
from sqloracle import engine, PdmEqpServo, PdmEqpTrace, loadTable, ConnectionSql
from utils.rabbitUtils import RabbitMQUtils


# 假设其他导入和初始化代码已经存在
app = Flask(__name__)
warnings.filterwarnings("ignore")
Session = sessionmaker(bind=engine)
logger = LoggerManager().logger
MultiProcessManager = MultiProcessManagerCl()

# 设备发生故障告警队列
# todo 发送消息队列逻辑优化
SendEqpAlarmQueue = RabbitMQClientCl(host=configData["RabbitmqCommunicationTest"]["host"], port=configData[
    "RabbitmqCommunicationTest"]["port"], userName=configData["RabbitmqCommunicationTest"]["userName"],
                                     passWord=configData["RabbitmqCommunicationTest"]["passWord"],
                                     queueName=configData["RabbitmqCommunicationTest"]["sendEqpAlarmQueue"])

# 算法发生异常告警队列
SendSysAlarmQueue = RabbitMQClientCl(host=configData["RabbitmqCommunicationTest"]["host"], port=configData[
    "RabbitmqCommunicationTest"]["port"], userName=configData["RabbitmqCommunicationTest"]["userName"],
                                     passWord=configData["RabbitmqCommunicationTest"]["passWord"],
                                     queueName=configData["RabbitmqCommunicationTest"]["sendSysAlarmQueue"])


def cleanupProcesses():
    """清理所有进程"""
    global processes
    for p in processes:
        if p.is_alive():
            p.terminate()
            p.join()
    processes.clear()


"""
功能：消息监听、任务处理、消息发送
1. 消息监听：监听RabbitMQ消息
2. 任务处理；接收消息进行解析，执行训练、推理任务；
3. 消息发送：任务执行后，将结果封装为消息返回RabbitMQ；
"""
class HandelMessage(object):
    # 获取rabbitMQ的连接
    conn = RabbitMQUtils.create_rabbit()
    # 接收MQ消息队列名
    rec_queue = configData["RabbitmqCommunicationTest"]["receiveQueue"]
    # 发送算法结果 MQ消息队列名
    rep_queue = configData["RabbitmqCommunicationTest"]["sendEqpAlarmQueue"]
    # 系统报警队列名
    sys_alarm_queue = configData["RabbitmqCommunicationTest"]["sendSysAlarmQueue"]

    # 创建全局Session实例
    session = Session()

    """
    功能：队列初始化
    """
    def __init__(self):
        RabbitMQUtils.receive(self.conn, self.rec_queue, self.handleMessage)  # 调用接收消息服务



    """
    功能：获取设备配置
    """
    def get_all_config(config, device_name):
        # 根据传入的device_name获取设备配置
        device_config = next((device for device in config['devices'] if device['device_name'] == device_name), None)

        return device_config

    """
    功能：处理消息
    """
    @classmethod
    def handleMessage(cls, ch, method, properties, body):
        try:
            print(f"received:{body.decode('utf-8')}")
            mqData = json.loads(body.decode())
            MultiProcessManager.addAndStartProcess(cls.processData, mqData)
        except json.JSONDecodeError as e:
            logger.error(f"JSON 解析错误: {e}")
        except Exception as e:
            logger.error(f"解析消息时发生错误: {e}")

        # todo 开启多进程
        # todo 交给算法处理
        # todo 返回消息
        pass

    """
    功能：抽数据以及算法处理 
    """

    @classmethod
    def processData(cls, mqData):
        try:
            logger.info(f"[PID {os.getpid()}] receive message:{mqData}")
            session = Session()
            traceData = session.query(PdmEqpTrace).filter(PdmEqpTrace.SERVO_ID == mqData['dataId']).all()
            dfTrace, dfTraceCols = ConnectionSql.tabToDf(traceData, PdmEqpTrace)
            dfTrace['SPEED_RATIO'] = pd.to_numeric(dfTrace['SPEED_RATIO'], errors='coerce')
            robot_speed = dfTrace['SPEED_RATIO'].mean(skipna=False)
            logger.info(f"[PID {os.getpid()}] robot speed mean:{robot_speed}")
            print('this is Trace', dfTrace)

            DynamicTable = loadTable(mqData['servoTableName'])
            servoData = session.query(DynamicTable).all()
            dfServo, dfServoCols = ConnectionSql.tabToDf(servoData, DynamicTable)

            device_config = next(
                (device for device in configData['devices'] if device['device_name'] == mqData["eqpName"]), None)
            start_time = time.time()
            handler = MyHandler(device_config)
            prediction = handler.on_created(dfServo, robot_speed)
            print('this is result', prediction)
            logger.info(f"[PID {os.getpid()}] ServoData  device name:{mqData['eqpName']}")
            end_time = time.time()

            start_datetime = datetime.fromtimestamp(start_time)
            end_datetime = datetime.fromtimestamp(end_time)
            start_time_str = start_datetime.strftime('%Y-%m-%d %H:%M:%S.%f')
            end_time_str = end_datetime.strftime('%Y-%m-%d %H:%M:%S.%f')

            max_result = max(item['result'] for item in prediction)
            message = {
                "id": mqData["id"],
                "state": "finished",
                "dataId": mqData["dataId"],
                "eqpName": mqData["eqpName"],
                "executor": "AIgoSvr-01",
                "startTime": start_time_str,
                "endTime": end_time_str,
                "result": max_result,
                "algo": prediction
            }

            print('this is message', message)
            # SendEqpAlarmQueue.send_message(json.dumps(message))
            RabbitMQUtils.send(cls.conn, cls.rep_queue, json.dumps(message))
            logger.info(f"[PID {os.getpid()}]  *************send algo result to server************ {message}")

        except Exception as e:
            logger.error(f"Error processing data: {e}")


def cleanupProcesses():
    """清理所有进程"""
    global processes
    for p in processes:
        if p.is_alive():
            p.terminate()
            p.join()
    processes.clear()



if __name__ == '__main__':
    try:
        HandelMessage()
        app.run(debug=True, use_reloader=True)
        # 当Flask应用退出时，清理所有进程
        atexit.register(cleanupProcesses)
    except Exception as e:
        traceback.print_exc()  # 打印详细的错误信息
        logger.error("\n" + "启动错误：" + traceback.format_exc())
