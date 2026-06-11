# -*- coding: utf-8 -*-
# @Time    : 2024/12/6 15:34
# @Author  :
# @ProjectName :PyCharm
# @File    : app.py
# @Description :
import os
import traceback
import time
import json
import atexit
import warnings
import pandas as pd
import multiprocessing
from flask import Flask
from datetime import datetime, timedelta
from models.SIPDM_V9 import SIPDM
from sqlalchemy.orm import sessionmaker
from utils.rabbitconn import RabbitMQClientCl
from utils.tools import LoggerManager, configData
from utils.multiprocessmanager import MultiProcessManagerCl
from utils.postgresql import engine, PdmEqpTrace, loadTable, ConnectionSql,pdm_eqp_threshold_config,pdm_eqp_diagnose_result
from sqlalchemy import func

app = Flask(__name__)
warnings.filterwarnings("ignore")
Session = sessionmaker(bind=engine)
logger = LoggerManager().logger
MultiProcessManager = MultiProcessManagerCl(max_processes = configData["max_processes"])

# 设备发生故障告警队列
# todo 发送消息队列逻辑优化
SendEqpAlarmQueue = RabbitMQClientCl(host=configData["Rabbitmq"]["host"], port=configData["Rabbitmq"]["port"],
                                     userName=configData["Rabbitmq"]["userName"],passWord=configData["Rabbitmq"]["passWord"],
                                     queueName=configData["Rabbitmq"]["sendEqpAlarmQueue"])

# 算法发生异常告警队列
SendSysAlarmQueue = RabbitMQClientCl(host=configData["Rabbitmq"]["host"], port=configData["Rabbitmq"]["port"],
                                     userName=configData["Rabbitmq"]["userName"],passWord=configData["Rabbitmq"]["passWord"],
                                     queueName=configData["Rabbitmq"]["sendSysAlarmQueue"])


def cleanupProcesses():
    """清理所有进程"""
    global processes
    for p in processes:
        if p.is_alive():
            p.terminate()
            p.join()
    processes = []

class ReceiveMqCl(RabbitMQClientCl):

    @staticmethod
    def get_all_config(config, device_name):
        # 根据传入的device_name获取设备配置
        device_config = next((device for device in config['devices'] if device['device_name'] == device_name), None)
        return device_config

    @staticmethod
    def handleMessage(body):
        print(f"received:{body.decode('utf-8')}")
        mqData = json.loads(body.decode())
        MultiProcessManager.addAndStartProcess(ReceiveMqCl.processData, mqData)
        pass

    @staticmethod
    def processData(mqData):
        global threshold_axis, dfServo, robot_speed, dfthreshold_axis
        logger.info(f"[PID {os.getpid()}] receive MQ message:{mqData}")
        session = Session()
        # 查找阈值
        try:
            threshold_axis = session.query(pdm_eqp_threshold_config).filter(pdm_eqp_threshold_config.eqp_name ==  mqData["eqpName"]).all()
            dfthreshold_axis, _ = ConnectionSql.tabToDf(threshold_axis, pdm_eqp_threshold_config)
            logger.info(f"[PID {os.getpid()}] get threshold")
        except Exception as e:
            logger.info(f"[PID {os.getpid()}] threshold 报错: {e}")

        # 查找TRACE文件
        try:
            traceData = session.query(PdmEqpTrace).filter(PdmEqpTrace.servo_id == mqData['dataId']).filter(
              PdmEqpTrace.trace_time >= (datetime.now() - timedelta(days=configData["PostgreSql"]["select_days"]))).order_by(PdmEqpTrace.trace_time).all()
            "dfTrace trace文件 df格式"""
            dfTrace, dfTraceCols = ConnectionSql.tabToDf(traceData, PdmEqpTrace)
            dfTrace['speed_ratio'] = pd.to_numeric(dfTrace['speed_ratio'], errors='coerce')
            robot_speed = dfTrace['speed_ratio'].mean(skipna=False)
            logger.info(f"[PID {os.getpid()}] get Trace file")
        except Exception as e:
            logger.info(f"[PID {os.getpid()}] traceData 报错: {e}")

        # 查找servodata 文件
        try:
            DynamicTable = loadTable(mqData['servoTableName'])
            servoData = session.query(DynamicTable).filter(DynamicTable.servo_id == mqData['dataId']).filter(
                DynamicTable.time >= (datetime.now() - timedelta(days=configData["PostgreSql"]["select_days"]))).order_by(DynamicTable.time).all()
            dfServo, dfServoCols = ConnectionSql.tabToDf(servoData, DynamicTable)
            logger.info(f"[PID {os.getpid()}] get servodata")
        except Exception as e:
            logger.info(f"[PID {os.getpid()}] servodata 报错: {e}")

        # 创建MyHandler实例并传入配置信息
        axis_name = ['Z1','X', 'TH', 'RR', 'RL', 'Z2']
        device_config = next((device for device in configData['devices'] if device['device_name'] == mqData["eqpName"]),
                             None)
        start_time = time.time()
        PDM = SIPDM(device_config)
        # 变速检测，speed_change_label会一直持续到model_change_label变化，model_change_label只变化一次
        # speed_change_label, model_change_label = PDM.check_speed(mqData["eqpName"], robot_speed)
        speed_change_label = False
        model_change_label = False
        prediction = PDM.process_rawdata(dfServo, robot_speed, dfthreshold_axis,axis_name, speed_change_label)
        logger.info(f"[PID {os.getpid()}] ServoData  device name:{mqData['eqpName']}")
        end_time = time.time()
        # 将时间戳转换为datetime对象
        start_datetime = datetime.fromtimestamp(start_time)
        end_datetime = datetime.fromtimestamp(end_time)
        start_time_str = start_datetime.strftime('%Y-%m-%d %H:%M:%S.%f')
        end_time_str = end_datetime.strftime('%Y-%m-%d %H:%M:%S.%f')

        max_result = max(item['result'] for item in prediction)
        message = {
            "id": mqData["id"],  # 消息传过来的
            "state": "finished",  # 算法是否正常或异常完成
            "data_id": mqData["dataId"],  # 消息传过来的
            "eqpName": mqData["eqpName"],  # 消息传过来的
            "executor": "AIgoSvr-02",  # 默认值
            "startTime": start_time_str,  # 算法开始执行时间
            "endTime": end_time_str,  # 算法开始执行时间
            "result": max_result,  # 整台设备，跟下面保持一致：0，1，2
            "algo": prediction,
        }
        # 使用实例调用 send_message 方法
        SendEqpAlarmQueue.send_message(json.dumps(message, ensure_ascii=False, indent=4))
        logger.info(f"[PID {os.getpid()}]  *************send algo result to server************ {message}")


        # # 模型，阈值更新
        # upgrade_label = PDM.check_upgrade(threshold_axis, configData, model_change_label)
        # if upgrade_label:
        #     try:
        #         #目前只select了诊断值，没读feature,只读取2*model_upgrade_datas条数据
        #         axis_feature_data = (session.query(pdm_eqp_diagnose_result.eqp_name,pdm_eqp_diagnose_result.key_name,
        #                             pdm_eqp_diagnose_result.time,pdm_eqp_diagnose_result.value,pdm_eqp_diagnose_result.result).filter
        #                              (pdm_eqp_diagnose_result.eqp_name == mqData["eqpName"]).filter
        #                              (pdm_eqp_diagnose_result.result == 0).filter
        #                              (pdm_eqp_diagnose_result.time >= (datetime.now() - timedelta(days=5))).order_by
        #                              (pdm_eqp_diagnose_result.time).limit(2 * configData["auto_update"]['model_upgrade_datas']).all())
        #         df_axis_feature_data = pd.DataFrame(axis_feature_data, columns=["eqp_name", "key_name", "time","value"])
        #         new_threshold_axis_dict = PDM.auto_upgrade(df_axis_feature_data, axis_name,mqData["eqpName"], configData)
        #         # # 查询并更新数据
        #         session = Session()
        #         for axis_name, new_value in new_threshold_axis_dict.items():
        #             session.query(pdm_eqp_threshold_config).filter(
        #                 pdm_eqp_threshold_config.eqp_name == mqData["eqpName"],
        #                 pdm_eqp_threshold_config.key_name == axis_name
        #             ).update({
        #                 "axis_threshold": str(new_value[0]),
        #                 "update_time": new_value[1]
        #             })
        #         logger.info(f"[PID {os.getpid()}] {mqData['eqpName']} model upgrade successful!")
        #     except Exception as e:
        #         logger.debug(f"upgrade threshold 报错: {e}")
        #     session.commit()
        # session.close()

if __name__ == '__main__':
    multiprocessing.freeze_support()
    ReceiveQueue = ReceiveMqCl(host=configData["Rabbitmq"]["host"], port=configData[
        "Rabbitmq"]["port"], userName=configData["Rabbitmq"]["userName"],
                               passWord=configData["Rabbitmq"]["passWord"],
                               queueName=configData["Rabbitmq"]["receiveQueue"])
    try:
        ReceiveQueue.receive_messages(ReceiveQueue.handleMessage)
        MultiProcessManager.joinProcesses()
        app.run(host='0.0.0.0', port=5055, debug=True, use_reloader=True)
        # 当Flask应用退出时，清理所有进程
        atexit.register(cleanupProcesses)
    except Exception as e:
        traceback.print_exc()  # 打印详细的错误信息
        logger.error("\n" + "algo server error: " + traceback.format_exc())



