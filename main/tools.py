#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/4/12 10:18
# @Author  : 
# @ProjectName :PyCharm
# @File    : tools.py
# @Description :工具类文件
import logging
import os
from datetime import datetime, timedelta
from logging.handlers import TimedRotatingFileHandler

import yaml

currentRoot = os.path.dirname(__file__)


# def create_dirs(*paths):
#     """
#     :param path: 需要创建文件夹的路径，支持迭代创建
#     """
#     for path in paths:
#         os.makedirs(path, exist_ok=True)


# class ModelConfig:
# 	def __init__(self, config_path):
# 		with open(config_path, 'r', encoding='utf-8') as file:
# 			config_data = yaml.safe_load(file)
# 		self.data_process = config_data.get('DataProcess', {})
# 		self.model_para = config_data.get('ModelPara', {})
# 		self.eval_gru = config_data.get('EvalGru', {})
# 		self.device_30R1 = config_data.get('Device30R1', {})
# 		self.device_60R5 = config_data.get('Device60R5', {})
# 		# self.deviceinfo = config_data['Deviceinfo']
# 		self.logger = config_data.get('Logger', {})
# 		self.rabbitmq = config_data.get('RabbitmqCommunication', {})
# 		self.postgresql = config_data.get('Postgresql', {})
# 		self.feature = config_data.get('Feature', {})
# 		self.modelpara = config_data.get('ModelPara', {})
#
# 	@property
# 	def postgre_host(self):
# 		return self.postgresql.get('host')
#
# 	@property
# 	def postgre_port(self):
# 		return self.postgresql.get('port')
#
# 	@property
# 	def postgre_username(self):
# 		return self.postgresql.get('username')
#
# 	@property
# 	def postgre_password(self):
# 		return self.postgresql.get('password')
#
# 	@property
# 	def postgre_database(self):
# 		return self.postgresql.get('database')
#
# 	@property
# 	def monitor_dir(self):
# 		return self.data_process.get('monitor_dir')
#
# 	@property
# 	def modle_para_name(self):
# 		return self.model_para.get('name')
#
# 	@property
# 	def positive_threshold(self):
# 		return self.model_para.get('positive_threshold')
#
# 	@property
# 	def negative_threshold(self):
# 		return self.model_para.get('negative_threshold')
#
# 	@property
# 	def frequence(self):
# 		return self.model_para.get('frequence')
#
# 	@property
# 	def para_index(self):
# 		return self.model_para.get('para_index')
#
# 	@property
# 	def model_path(self):
# 		return self.eval_gru.get('model_path')
#
# 	@property
# 	def gru_threshold(self):
# 		return self.eval_gru.get('gru_threshold')
#
# 	@property
# 	def gru_ratio(self):
# 		return self.eval_gru.get('ratio')
#
# 	@property
# 	def gru_name(self):
# 		return self.eval_gru.get('name')
#
# 	@property
# 	def device_30r1_name(self):
# 		return self.device_30R1.get('name')
#
# 	@property
# 	def device_30r1_axis_name(self):
# 		return self.device_30R1.get('axis_name')
#
# 	@property
# 	def device_60r5_name(self):
# 		return self.device_60R5.get('name')
#
# 	@property
# 	def device_60r5_axis_name(self):
# 		return self.device_60R5.get('axis_name')
#
# 	@property
# 	def devicename_axisname1(self):
# 		return list(self.devicename_axisname.values())
#
# 	@property
# 	def logger_logger(self):
# 		return self.logger.get('monitor_logger')
#
# 	@property
# 	def logger_name(self):
# 		return self.logger.get('logger_name')
#
# 	@property
# 	def logger_path(self):
# 		return self.logger.get('logger_path')
#
# 	@property
# 	def logger_prefix(self):
# 		return self.logger.get('logger_prefix')
#
# 	@property
# 	def logger_when(self):
# 		return self.logger.get('when')
#
# 	@property
# 	def logger_interval(self):
# 		return self.logger.get('interval')
#
# 	@property
# 	def logger_backupCount(self):
# 		return self.logger.get('backuoCount')
#
# 	# @property
# 	# def logger_level(self):
# 	#     return self.logger.get('level')
#
# 	@property
# 	def rabbitmq_queue_name(self):
# 		return self.rabbitmq.get('queue_name')
#
# 	@property
# 	def rabbitmq_host(self):
# 		return self.rabbitmq.get('host')
#
# 	@property
# 	def rabbitmq_port(self):
# 		return self.rabbitmq.get('port')
#
# 	@property
# 	def rabbitmq_username(self):
# 		return self.rabbitmq.get('username')
#
# 	@property
# 	def rabbitmq_password(self):
# 		return self.rabbitmq.get('password')
#
# 	@property
# 	def featuredirpath(self):
# 		return self.feature.get('featuredirpath')
#
# 	@property
# 	def featurecsv(self):
# 		return self.feature.get('feature_csv_name')
#
# 	@property
# 	def featureaxis(self):
# 		return self.feature.get('featureaxis')
#
# 	@property
# 	def speed_threshold(self):
# 		return self.feature.get('speedthreshold')
#
# 	@property
# 	def torque_threshold(self):
# 		return self.feature.get('torquethreshold')
#
# 	@property
# 	def position_threshold(self):
# 		return self.feature.get('positionthreshold')
#
# 	@property
# 	def rsb30r1_positive_sample_path(self):
# 		return self.modelpara.get('rsb30r1_positive_sample_path')
#
# 	@property
# 	def rsb30r1_threshold(self):
# 		return self.modelpara.get('rsb30r1_threshold')
#
# 	@property
# 	def rsb011222_positive_sample_path(self):
# 		return self.modelpara.get('rsb011222_positive_sample_path')
#
# 	@property
# 	def rsb011222_threshold(self):
# 		return self.modelpara.get('rsb011222_threshold')


class LoggerManager:
	def __init__(self):
		"""
        初始化日志管理器
        :param loggerName: 日志器名称
        :param logDirectory: 日志文件存放目录
        :param logPrefix: 日志文件前缀
        :param when: 旋转时间点，支持'interval'（间隔时间）、'midnight'（每天午夜）、'W0'~'W6'（每周某天的午夜）等
        :param interval: 间隔时间单位（当when为'interval'时有效）
        :param backupCount: 保留的旧日志文件个数
        :param level: 日志级别
        """
		self.loggerName = configData["Logger"]["loggerName"]
		self.logDirectory = configData["Logger"]["loggerPath"]
		self.logPrefix = configData["Logger"]["loggerPrefix"]
		self.when = configData["Logger"]["when"]
		self.interval = configData["Logger"]["interval"]
		self.backupCount = configData["Logger"]["backupCount"]
		self.level = logging.INFO
		self.formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
		# 确保日志目录存在
		if not os.path.exists(self.logDirectory):
			os.makedirs(self.logDirectory)
		# 初始化日志器
		self.logger = logging.getLogger(self.loggerName)
		self.logger.setLevel(self.level)
		# 添加日志处理器
		self.addHandlers()

	def addHandlers(self):
		if not self.logger.hasHandlers():
			"""添加日志处理器"""
			# 文件处理器，按日期分割日志
			date_str = datetime.now().strftime('%Y-%m-%d')
			fileHandler = TimedRotatingFileHandler(os.path.join(self.logDirectory, f'{date_str}.log'),
			                                       when=self.when,
			                                       interval=self.interval,
			                                       backupCount=self.backupCount,
			                                       encoding='utf-8')
			fileHandler.setFormatter(self.formatter)

			# 控制台处理器
			consoleHandler = logging.StreamHandler()
			consoleHandler.setFormatter(self.formatter)

			self.logger.addHandler(fileHandler)
			self.logger.addHandler(consoleHandler)

	def removeOldLogs(self, days=30):
		"""
        删除过期日志文件
        :param days: 保留日志的天数，超过这个天数的日志将被删除
        """
		now = datetime.now()
		threshold = now - timedelta(days=days)
		for filename in os.listdir(self.logDirectory):
			if filename.startswith(self.logPrefix) and filename.endswith('.log'):
				try:
					fileDateStr = filename.split('.')[0].split('_')[-1]  # 提取日期部分
					fileDate = datetime.strptime(fileDateStr, '%Y-%m-%d')
					if fileDate < threshold:
						os.remove(os.path.join(self.logDirectory, filename))
						print(f"Deleted old log file: {filename}")
				except ValueError:
					continue




def getYamlData(path):
	with open(path, 'r', encoding='utf-8') as f:
		configData = yaml.load(f.read(), Loader=yaml.FullLoader)
		return configData


configData = getYamlData('../config/config.yaml')  # 配置文件类
# print(configData)
