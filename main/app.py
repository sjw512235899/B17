#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/5/6 15:00
# @Author  : 
# @ProjectName :PyCharm
# @File    : app.py
# @Description :使用flask框架
import atexit
import json
import multiprocessing
import os
import threading
import warnings
import pandas as pd
import pika
import torch
import yaml
from flask import Flask
from sqlalchemy.orm import sessionmaker, class_mapper, Session
from Tools import LoggerManager
from models.MODEL_RSB011222_V2 import Model_Rsb011222
from models.Model import Models
from models.evalgru import EvalGruRun
from sqlalchemypostgre import TableRSB30R1, TableRSB60R5, PredictionByPostgre, engine

app = Flask(__name__)
warnings.filterwarnings("ignore")
processes = []


# process_queue = Queue(maxsize=os.cpu_count())  # 设置进程数最大为cpi核心数
# process_queue = Queue()

def getYamlData(path):
	with open(path, 'r', encoding='utf-8') as f:
		configData = yaml.load(f.read(), Loader=yaml.FullLoader)
		return configData


lock = threading.Lock()
Session = sessionmaker(bind=engine)
device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
configData = getYamlData('../config/config.yaml')  # 配置文件类
logger = LoggerManager().logger


def tabToDf(tables):
	"""

    :param tables: 从数据库读出来的表
    :return: df
    """
	# 获取TableRSB30R1类的所有列名
	columns = [c.key for c in class_mapper(TableRSB30R1).columns]
	# 将查询结果转换为字典列表
	data = [row.__dict__ for row in tables]
	# 从字典列表中构建DataFrame
	data_frame = pd.DataFrame([row for row in data if row.pop('_sa_instance_state', None) is not None], columns=columns)
	return data_frame, columns


def dfConvert(df, cols):
	df = df[['eventtime', 'speed', 'torque', 'position']]
	df.set_index('eventtime', inplace=True)
	# for col in cols:
	#     if col in df.columns:
	#         df[col] = df[col].astype(float, errors='ignore')
	#     else:
	#         logger.warning(f"警告：列'{col}'不存在与Dataframe中，已跳过")
	df = df[['speed', 'torque', 'position']].astype(float)
	# df = df[['eventtime', 'speed', 'torque', 'position']]
	df = df[(df['speed'] > float(25)) | (df['speed'] < float(-25))].dropna()
	return df


def insertDatabase(table_cols, loss, predict_state, feature_result):
	insPost = PredictionByPostgre()
	if table_cols:
		# 获取第一条数据
		first_record = table_cols[0]
		insPost.devicename = first_record.devicename
		insPost.thresholdset = str(config_data.gru_ratio)
		insPost.filename = first_record.filename
		insPost.runtime = first_record.eventtime
		insPost.thresholdrealtime = str(loss)
		insPost.predictedstate = predict_state
		if insPost.devicename == 'RSB30R1':
			insPost.axisname = 'track'
		else:
			insPost.axisname = '焊钳'
		insPost.speed_max = feature_result["speed_max"]
		insPost.speed_rms = feature_result["speed_rms"]
		insPost.speed_kur = feature_result["speed_kur"]
		insPost.torque_max = feature_result['torque_max']
		insPost.torque_rms = feature_result['torque_rms']
		insPost.torque_kur = feature_result['torque_kur']
		insPost.position_max = feature_result["position_max"]
		insPost.position_rms = feature_result["position_rms"]
		insPost.position_kur = feature_result["position_kur"]


	else:
		logger.error("table_cols is null")

	return insPost


def process_30R1(message):
	"""处理消息30R1的函数"""
	device_name = message["deviceName"]
	file_name = message["fileName"]
	logger.info(f"[PID {os.getpid()}] Processing {device_name}：{file_name}")

	# # 构建连接字符串
	# connection_string = f'postgresql+psycopg2://{config_data.postgre_username}:{config_data.postgre_password}@{config_data.postgre_host}:{config_data.postgre_port}/{config_data.postgre_database}'
	# # 创建引擎
	# engine = create_engine(url=connection_string, echo=False)
	session = Session()
	tables = session.query(TableRSB30R1).filter(TableRSB30R1.filename == file_name).all()
	data_frame, table_cols = tabToDf(tables)  # 表转换成df
	# 关闭session
	logger.info(f'[PID {os.getpid()}] Number of Database:{len(tables)},Number of Dataframe:{data_frame.shape[0]}')
	# print("rsb30r1data", data_frame)
	try:
		data_frame = dfConvert(data_frame, ['speed', 'torque', 'position'])
	except Exception as e:
		logger.error(e)
	if data_frame.shape[0] == 0:
		logger.info("RSB30R1机器停止生产")
	else:
		try:
			# method1
			pred_status, pred = EvalGruRun(data_frame, config_data.model_path, device, config_data.gru_threshold).run()

			# method2
			state, loss, feature_result = Models(data_frame, config_data.rsb30r1_positive_sample_path,
			                                     config_data.rsb30r1_threshold).main()
			logger.info(f"RSB30R1 Method2 result:{pred_status},{pred}")

			# 把预测结果写入数据库
			insPost = insertDatabase(tables, loss, state, feature_result)
			session = Session()
			session.add(insPost)
			# 提交会话以保存更改
			session.commit()
			logger.info(f'[PID {os.getpid()}] {insPost.filename} insert success')
		except Exception as e:
			logger.error(f'[PID {os.getpid()}] {e}')

	session.close()



def process_60R5(message):
	"""处理消息60R5的函数"""
	device_name = message["deviceName"]
	file_name = message["fileName"]
	logger.info(f"[PID {os.getpid()}] Processing {device_name}：{file_name}")

	# # 构建连接字符串
	# connection_string = f'postgresql+psycopg2://{config_data.postgre_username}:{config_data.postgre_password}@{config_data.postgre_host}:{config_data.postgre_port}/{config_data.postgre_database}'
	# # 创建引擎
	# engine = create_engine(url=connection_string, echo=False)
	session = Session()
	tables = session.query(TableRSB60R5).filter(TableRSB60R5.filename == file_name).all()

	data_frame, table_cols = tabToDf(tables)  # 表转换成df
	# 关闭session
	logger.info(f'[PID {os.getpid()}] Number of Database:{len(tables)},Number of Dataframe:{data_frame.shape[0]}')
	# print("rsb011222data",data_frame)
	try:
		data_frame1 = dfConvert(data_frame, ['speed', 'torque', 'position'])
	except Exception as e:
		logger.error(e)

	if data_frame1.shape[0] == 0:
		logger.info("rsb011222机器停止生产")
	else:
		try:
			# method1
			state, loss, feature_result = Models(data_frame, config_data.rsb011222_positive_sample_path,
			                                     config_data.rsb011222_threshold).main()

			# method2
			pred_status, pred = Model_Rsb011222(data_frame, config_data.featuredirpath, config_data.featurecsv,
			                                    config_data.featureaxis, config_data.speed_threshold,
			                                    config_data.torque_threshold,
			                                    config_data.position_threshold, logger).run()

			# print(pred_status)
			logger.info(f"RSB011222 Method2 {file_name}result:{pred_status},{pred}")

			insPost = insertDatabase(tables, loss, state, feature_result)
			logger.info(f'[PID {os.getpid()}] RSB011222 ZH RESULT:    state:{state}, loss:{loss}')
			# session = Session()
			session.add(insPost)
			# 提交会话以保存更改
			session.commit()
			logger.info(f'[PID {os.getpid()}] {insPost.filename} inster success')
		# 关闭会话

		except Exception as e:
			logger.error(f'[PID {os.getpid()}] {e}')
	session.close()


def startProcess(function, message):
	"""启动新进程执行给定的函数，但先检查队列是否已满"""
	p = multiprocessing.Process(target=function, args=(message,))
	p.start()


# processes.append(p)


def callback(ch, method, properties, body):
	parsed_data = json.loads(body.decode())  # 解析传过来的信息
	if parsed_data["deviceName"] == "RSB30R1":
		startProcess(process_30R1, parsed_data)
	elif parsed_data["deviceName"] == "RSB011222":
		startProcess(process_60R5, parsed_data)
	else:
		print(f"Unsupported message type: {parsed_data}")


# 队列中有消息来时，调用callback函数
# channel.basic_consume(queue=config_data.rabbitmq_queue_name, on_message_callback=callback, auto_ack=True)
# print(' [*] Waiting for messages. To exit press CTRL+C')
# channel.start_consuming()


def cleanupProcesses():
	"""清理所有进程"""
	global processes
	for p in processes:
		if p.is_alive():
			p.terminate()
			p.join()
	processes = []


def startRabbitmqListener():
	connection = pika.BlockingConnection(pika.ConnectionParameters(host=configData['RabbitmqCommunication']['host'],
	                                                               port=configData['RabbitmqCommunication']['port'],
	                                                               virtual_host='/',
	                                                               heartbeat=0,
	                                                               credentials=pika.PlainCredentials(
		                                                               username=configData['RabbitmqCommunication'][
			                                                               'userName'],
		                                                               password=configData['RabbitmqCommunication']['host'])
	                                                               ))
	channel = connection.channel()  # 创建一个通道

	# channel.queue_declare(queue=config_data.rabbitmq_queue_name)  # 声明队列
	channel.basic_consume(queue=configData['RabbitmqCommunication']['queueName'], on_message_callback=callback,
	                      auto_ack=True)
	# print(' [*] Waiting for messages. To exit press CTRL+C')
	channel.start_consuming()


# rabbitmqListener(channel)


# @app.route('/')
# def hello_world():
#     return 'Hello, World! Your Flask app is running and listening to RabbitMQ with custom process management.'


if __name__ == '__main__':
	# rabbitmq_thread = threading.Thread(target=startRabbitmqListener)  # 线程启动后执行start_rabbitmq_listener函数
	# rabbitmq_thread.daemon = True  # 设置为守护线程
	# rabbitmq_thread.start()  # 启动进程
	startRabbitmqListener()
	app.run(debug=True, use_reloader=True)
	# 当Flask应用退出时，清理所有进程
	atexit.register(cleanupProcesses)
