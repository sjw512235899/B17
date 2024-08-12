#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/8/6 15:34
# @Author  : 
# @ProjectName :PyCharm
# @File    : app_1.py
# @Description :

import atexit
import json
import multiprocessing
import os
import threading
import warnings
import pandas as pd
import pika
# import torch
import yaml
from flask import Flask
from sqlalchemy.orm import sessionmaker
from main.multiprocessmanager import MultiProcessManagerCl
from main.rabbitconn import RabbitMQClientCl
from main.sqloracle import engine, PdmEqpServo, PdmEqpTrace, loadTable, ConnectionSql
from tools import LoggerManager, configData


app = Flask(__name__)
warnings.filterwarnings("ignore")
Session = sessionmaker(bind=engine)

# device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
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
	def handleMessage(body):
		# todo 在这里接收到消息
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
		traceData = session.query(PdmEqpTrace).filter(PdmEqpTrace.SERVO_ID == mqData['dataId']).all()
		"""dfTrace trace文件 df格式"""
		dfTrace, dfTraceCols = ConnectionSql.tabToDf(traceData, PdmEqpTrace)
		# print(data_frame)
		logger.info(f"[PID {os.getpid()}] get Trace file:{mqData['dataId']}")
		# 查找 servodata 文件
		DynamicTable = loadTable(mqData['servoTableName'])
		servoData = session.query(DynamicTable).all()
		"""dfServo servo文件 df格式"""
		dfServo, dfServoCols = ConnectionSql.tabToDf(servoData, DynamicTable)
		print(dfServo)
		logger.info(f"[PID {os.getpid()}] get Servo file:{mqData['servoTableName']}")
		# todo 送入算法

		pass
	# 返回给rabbitmq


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
