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
import joblib
import yaml

currentRoot = os.path.dirname(__file__)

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


def getYamlData(relative_path):
	# 获取当前脚本的目录
	current_dir = os.path.dirname(os.path.abspath(__file__))
	# 构建绝对路径
	absolute_path = os.path.join(current_dir, relative_path)
	with open(absolute_path, 'r', encoding='utf-8') as f:
		configData = yaml.load(f.read(), Loader=yaml.FullLoader)
	return configData


def get_absolute_path(relative_path):
	# 获取当前脚本的目录
	current_dir = os.path.dirname(os.path.abspath(__file__))
	# 构建绝对路径
	absolute_path = os.path.normpath(os.path.join(current_dir, relative_path))

	# Some devices store artifacts under subfolders (e.g. config/<device>/{scalers,models}/...)
	# while others store them directly under config/<device>/.
	# To be robust across both layouts, try a few fallbacks before failing.
	candidates = [absolute_path]

	if not os.path.exists(absolute_path):
		# Try inserting known subfolders right before the filename
		base_dir, filename = os.path.split(absolute_path)
		for sub in ("scalers", "models"):
			candidates.append(os.path.join(base_dir, sub, filename))

	for path in candidates:
		if os.path.exists(path):
			return joblib.load(path)

	raise FileNotFoundError(
		f"Artifact not found. Tried: {candidates}"
	)

configData = getYamlData('../config/config.yaml')  # 配置文件类
# print(configData)
