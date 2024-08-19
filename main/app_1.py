#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/8/6 15:34
# @Author  : 
# @ProjectName :PyCharm
# @File    : app_1.py
# @Description :
import os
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

app = Flask(__name__)
warnings.filterwarnings("ignore")
Session = sessionmaker(bind=engine)
logger = LoggerManager().logger
MultiProcessManager = MultiProcessManagerCl()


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

		# todo 开启多进程
		# todo 交给算法处理
		# todo 返回消息
		pass

	@staticmethod
	def processData(mqData):
		# 创建 Session 实例
		session = Session()
		# 查找TRACE文件
		try:
			traceData = session.query(PdmEqpTrace).filter(PdmEqpTrace.SERVO_ID == mqData['dataId']).all()
			"dfTrace trace文件 df格式"""
			dfTrace, dfTraceCols = ConnectionSql.tabToDf(traceData, PdmEqpTrace)
			dfTrace['SPEED_RATIO'] = pd.to_numeric(dfTrace['SPEED_RATIO'], errors='coerce')
			robot_speed = dfTrace['SPEED_RATIO'].mean(skipna=False)
			print('this is Trace', dfTrace)
		except:
			print("traceData 报错")
		""

		logger.info(f"[PID {os.getpid()}] get Trace file:{mqData['dataId']}")
		# 查找 servodata 文件
		DynamicTable = loadTable(mqData['servoTableName'])
		servoData = session.query(DynamicTable).all()
		"""dfServo servo文件 df格式"""
		dfServo, dfServoCols = ConnectionSql.tabToDf(servoData, DynamicTable)
		print('this is Servodata', dfServo)

		# 创建MyHandler实例并传入配置信息
		columns_list = ['Time', 'PositionError_RR', 'Speed_RR', 'PositionError_RL', 'Speed_RL',
		                'PositionError_Z1', 'Speed_Z1', 'PositionError_TH', 'Speed_TH',
		                'PositionError_X', 'Speed_X', 'PositionError_Z2', 'Speed_Z2',
		                'Torque_RR', 'Torque_RL', 'Torque_Z1', 'Torque_TH', 'Torque_X', 'Torque_Z2']
		selected_df = dfServo[
			['TIME', 'RR_PD', 'RR_S', 'RL_PD', 'RL_S', 'Z1_PD', 'Z1_S', 'TH_PD', 'TH_S', 'X_PD', 'X_S', 'Z2_PD', 'Z2_S',
			 'RR_T', 'RL_T', 'Z1_T', 'TH_T', 'X_T', 'Z2_T']].copy()

		selected_df.columns = columns_list
		numeric_columns = [col for col in selected_df.columns if col != 'Time']
		selected_df[numeric_columns] = selected_df[numeric_columns].apply(pd.to_numeric, errors='coerce')
		selected_df.set_index('Time', inplace=True)

		# device_name = 'IN01'
		device_config = next((device for device in configData['devices'] if device['device_name'] == mqData["eqpName"]), None)
		start_time = time.time()
		handler = MyHandler(device_config)
		prediction = handler.on_created(selected_df, robot_speed)
		print('this is result', prediction)
		logger.info(f"[PID {os.getpid()}] get Servo file:{mqData['servoTableName']}")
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

		# 创建 RabbitMQClientCl 实例
		send_client = RabbitMQClientCl(host=configData["RabbitmqCommunicationTest"]["host"], port=configData[
			"RabbitmqCommunicationTest"]["port"], userName=configData["RabbitmqCommunicationTest"]["userName"],
		                               passWord=configData["RabbitmqCommunicationTest"]["passWord"],
		                               queueName=configData["RabbitmqCommunicationTest"]["sendEqpAlarmQueue"])

		# 使用实例调用 send_message 方法
		print('this is message', message)
		send_client.send_message(json.dumps(message))


if __name__ == '__main__':
	ReceiveQueue = ReceiveMqCl(host=configData["RabbitmqCommunicationTest"]["host"], port=configData[
		"RabbitmqCommunicationTest"]["port"], userName=configData["RabbitmqCommunicationTest"]["userName"],
	                           passWord=configData["RabbitmqCommunicationTest"]["passWord"],
	                           queueName=configData["RabbitmqCommunicationTest"]["receiveQueue"])
	# 设备发生故障告警队列
	SendEqpAlarmQueue = ReceiveMqCl(host=configData["RabbitmqCommunicationTest"]["host"], port=configData[
		"RabbitmqCommunicationTest"]["port"], userName=configData["RabbitmqCommunicationTest"]["userName"],
	                                passWord=configData["RabbitmqCommunicationTest"]["passWord"],
	                                queueName=configData["RabbitmqCommunicationTest"]["sendEqpAlarmQueue"])

	# 算法发生异常告警队列
	SendSysAlarmQueue = ReceiveMqCl(host=configData["RabbitmqCommunicationTest"]["host"], port=configData[
		"RabbitmqCommunicationTest"]["port"], userName=configData["RabbitmqCommunicationTest"]["userName"],
	                                passWord=configData["RabbitmqCommunicationTest"]["passWord"],
	                                queueName=configData["RabbitmqCommunicationTest"]["sendSysAlarmQueue"])

	ReceiveQueue.receive_messages(ReceiveQueue.handleMessage)

	app.run(debug=True, use_reloader=True)
	# 当Flask应用退出时，清理所有进程
	atexit.register(cleanupProcesses)
