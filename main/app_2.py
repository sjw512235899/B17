#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/8/6 15:34
# @Author  : 
# @ProjectName :PyCharm
# @File    : app_1.py
# @Description :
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
        print(f"received:{body.decode('utf-8')}")
        mqData = json.loads(body.decode())
        MultiProcessManager.addAndStartProcess(cls.processData, mqData)

        # todo 开启多进程
        # todo 交给算法处理
        # todo 返回消息
        pass

    """
    功能：抽数据以及算法处理 
    """
    @staticmethod
    def processData(mqData):

        logger.info(f"[PID {os.getpid()}] receive message:{mqData}")
        # 创建 Session 实例
        session = Session()
        # 查找TRACE文件
        try:
            traceData = session.query(PdmEqpTrace).filter(PdmEqpTrace.SERVO_ID == mqData['dataId']).all()
            "dfTrace trace文件 df格式"""
            dfTrace, dfTraceCols = ConnectionSql.tabToDf(traceData, PdmEqpTrace)
            dfTrace['SPEED_RATIO'] = pd.to_numeric(dfTrace['SPEED_RATIO'], errors='coerce')
            robot_speed = dfTrace['SPEED_RATIO'].mean(skipna=False)
            logger.info(f"[PID {os.getpid()}] robot speed mean:{robot_speed}")
            print('this is Trace', dfTrace)
        except Exception as e:
            logger.error(f"Error querying trace data: {e}")

        logger.info(f"[PID {os.getpid()}] get Trace file:{mqData['dataId']}")
        # 查找 servodata 文件
        DynamicTable = loadTable(mqData['servoTableName'])
        servoData = session.query(DynamicTable).all()
        """dfServo servo文件 df格式"""
        dfServo, dfServoCols = ConnectionSql.tabToDf(servoData, DynamicTable)

        # 创建MyHandler实例并传入配置信息
        device_config = next((device for device in configData['devices'] if device['device_name'] == mqData["eqpName"]),
                             None)
        start_time = time.time()
        handler = MyHandler(device_config)
        prediction = handler.on_created(dfServo, robot_speed)
        print('this is result', prediction)
        logger.info(f"[PID {os.getpid()}] ServoData  device name:{mqData['eqpName']}")
        end_time = time.time()
        # 将时间戳转换为datetime对象
        start_datetime = datetime.fromtimestamp(start_time)
        end_datetime = datetime.fromtimestamp(end_time)

        # 格式化为年月日时分秒毫秒的字符串
        start_time_str = start_datetime.strftime('%Y-%m-%d %H:%M:%S.%f')
        end_time_str = end_datetime.strftime('%Y-%m-%d %H:%M:%S.%f')

        max_result = max(item['result'] for item in prediction)
        # 合并预测结果与原始消息
        # 构造新的消息格式
        message = {
            "id": mqData["id"],  # 消息传过来的
            "state": "finished",  # 算法是否正常或异常完成
            "dataId": mqData["dataId"],  # 消息传过来的
            "eqpName": mqData["eqpName"],  # 消息传过来的
            "executor": "AIgoSvr-01",  # 默认值
            "startTime": start_time_str,  # 算法开始执行时间
            "endTime": end_time_str,  # 算法处理完成时间
            "result": max_result,  # 整台设备，跟下面保持一致：0，1，2
            "algo": prediction  # 结果列表
        }

        # 使用实例调用 send_message 方法
        print('this is message', message)
        SendEqpAlarmQueue.send_message(json.dumps(message))
        logger.info(f"[PID {os.getpid()}]  *************send algo result to server************ {message}")


if __name__ == '__main__':
    try:
        HandelMessage()
        app.run(debug=True, use_reloader=True)
        # 当Flask应用退出时，清理所有进程
        atexit.register(cleanupProcesses)
    except Exception as e:
        traceback.print_exc()  # 打印详细的错误信息
        logging.error("\n" + "启动错误：" + traceback.format_exc())
