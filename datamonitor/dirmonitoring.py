#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/4/19 下午1:11
# @Author  : 
# @ProjectName :PyCharm
# @File    : dirmonitoring.py
# @Description :
import os
import time
import torch
from sqlalchemy.orm import sessionmaker
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from codes.main.app import logger
from Test.WANGJIAN.sqlalchemybase import PredictionByMySql, engine
from Tools import ModelConfig
from codes.datamonitoring.dataprocess import DataProcess
from models.evalgru import EvalGruRun
from Test.WANGJIAN.RSB30R1.maxcardcontrol.max_card_control import MaxCardControl


class NewFileHandler(FileSystemEventHandler):
	def __init__(self, config_data):
		self.config_data = config_data
		# 最大值方法参数配置
		self.positive_threshold = config_data.positive_threshold  # 正向最大阈值
		self.negative_threshold = config_data.negative_threshold  # 负向最大阈值
		self.frequence = config_data.frequence  # 最大值发生频率
		self.para_index = config_data.para_index  # 研究对象
		self.model_path = config_data.model_path  # 模型路径
		self.gru_threshold = config_data.gru_threshold  # gru 模型阈值
		self.device_axis = config_data.deviceinfo

		# 创建log
		# self.logger = setupLogger('logger', config_data.logger_logger)

	def on_created(self, event):
		device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
		if event.is_directory:
			return None

		logger.info(f"New file created: {event.src_path}")
		logger.info(f"dormancy: 30S")
		time.sleep(15)

		filename = os.path.basename(event.src_path)
		try:
			df_realtime, run_time, txt_name = self.handle_new_file(filename)  # 实时数据,csv格式
			logger.info(f"Handle File :{txt_name}")
			devicename = txt_name.split('_')[1]
			# print(devicename)
			axisname = self.device_axis[devicename]
			# print(axisname)

			prediction_result = PredictionByMySql(devicename=devicename, axisname=axisname, runtime=run_time,
			                                      txtname=txt_name)
			"""最大值卡控"""
			result = MaxCardControl(self.positive_threshold, self.negative_threshold,
			                        self.frequence, self.para_index, logger).run(df_realtime)
			if result == True:
				state1 = '设备异常'
			else:
				state1 = '设备正常'
			logger.info(f"MaxCardControl :{state1}")
			prediction_result.thresholdname1 = self.config_data.modle_para_name
			# prediction_result.thresholdset1 = self.config_data.positive_threshold
			# prediction_result.thresholdrealtime1 = result
			prediction_result.predictedstate1 = state1

			"""GRU模型卡控阈值"""
			state2, loss = EvalGruRun(df_realtime, self.model_path, device, self.gru_threshold).run()
			prediction_result.thresholdname2 = self.config_data.gru_name
			prediction_result.thresholdset2 = self.config_data.gru_threshold
			prediction_result.thresholdrealtime2 = loss
			prediction_result.predictedstate2 = state2
			logger.info(f"DEEPWORK :{state2}")

			"""数据库部分"""
			Session = sessionmaker(bind=engine)
			# 每次执行数据库操作的时候都需要创建一个session
			session = Session()
			# 添加数据
			session.add(prediction_result)
			# 提交事务
			session.commit()
			# 关闭session
			session.close()
			logger.info(f"数据库插入成功")
		except Exception as e:
			logger.error(f"Error in handling created file '{filename}': {str(e)}")

	def handle_new_file(self, file_path):
		try:
			# print(f"Handling new file: {file_path}")
			txt_name = file_path.split('.gz')[0]
			# print("txt_name", txt_name)
			dataprocess = DataProcess(self.config_data.monitor_dir)
			"""监控到目录新生成的文件，df格式"""
			df, run_time = dataprocess.run(file_path)
			logger.info(f"{file_path} has been processed successfully")
			return df, run_time, txt_name
		except Exception as e:
			logger.error(f"Error occurred when handle_new_file '{file_path}': {str(e)}")


if __name__ == "__main__":

	config_path = '../config/config.yaml'
	config_data = ModelConfig(config_path)
	event_handler = NewFileHandler(config_data)
	observer = Observer()
	observer.schedule(event_handler, path=config_data.monitor_dir, recursive=False)
	observer.start()

	try:
		while True:
			time.sleep(3)
	except KeyboardInterrupt:
		observer.stop()
	except Exception as e:
		print(f"An unexpected error occurred: {str(e)}")
	finally:
		observer.join()
