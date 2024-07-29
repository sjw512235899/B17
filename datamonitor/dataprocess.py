#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/4/19 上午10:15
# @Author  : 
# @ProjectName :PyCharm
# @File    : dataprocess.py
# @Description :加载数据,转换成csv

import csv
import gzip
import os
from datetime import datetime, timedelta
import pandas as pd


class DataProcess:
	def __init__(self, gz_path):
		self.gz_path = gz_path

	def get_base_time_from_third_line(self, line):
		"""
        :param line:
        :return:
        """
		if line.strip().startswith('%### Run date:'):
			base_time_str = line[len("%### Run date: "):].strip()
			# self.dataprocessing_logger.info(f"基准时间为{datetime.strptime(base_time_str, '%Y-%m-%d %H:%M:%S')}")

			return datetime.strptime(base_time_str, '%Y-%m-%d %H:%M:%S')

	def process_gz_file(self, input_gz_path):
		with gzip.open(input_gz_path, 'rt', encoding='utf-8') as gzip_file:
			lines = gzip_file.readlines()

			#获取Time第一个数值，若为0，需要更新基准时间，并写入config.yaml中保存；若不为0，则使用基准时间

			# 从第三行获取基准时间
			base_time_line = lines[2]
			base_time = self.get_base_time_from_third_line(base_time_line)
			if base_time is None:
				raise ValueError("Cannot find the base time in the file.")
			# 数据集从第14行开始
			data_lines = lines[13:]
			header_skipped = False
			data_rows = []
			for row in csv.reader(data_lines, delimiter='\t'):
				if not header_skipped:
					if row and not row[0].startswith('%'):
						header_skipped = True
						continue
				elif header_skipped:
					try:
						time_offset = float(row[0])
						time_s = base_time + timedelta(milliseconds=time_offset * 1000)  # 精确到毫秒级
						speed = float(row[1]) if row[1] else None
						torque = float(row[2]) if row[2] else None
						position = float(row[3]) if row[3] else None
					except ValueError:
						# self.logger.error(f"Invalid value encountered at line: {row}")
						continue

					data_rows.append([time_s, speed, torque, position])
		return data_rows, base_time

	def transToDf(self, data_rows):

		# 使用pandas将数据转换为DataFrame并设置时间列为索引
		df = pd.DataFrame(data_rows, columns=['Time', 'Speed', 'Torque', 'Position'])
		df.set_index('Time', inplace=True)
		# 计算并输出空值的数量
		null_counts = df.isnull().sum()
		total_nulls = null_counts.sum()
		if total_nulls:
			# self.dataprocessing_logger.info(f"该文件存在{total_nulls}行空值,空值去除完成。")
			df = df.dropna()
		return df

	def run(self, filename):
		# 遍历文件夹中的.gz文件
		if filename.endswith(".txt.gz"):
			input_gz_file = os.path.join(self.gz_path, filename)
			base_name, _ = os.path.splitext(os.path.splitext(filename)[0])
			try:
				data_rows, run_time = self.process_gz_file(input_gz_file)
				dataframe = self.transToDf(data_rows)
				return dataframe, run_time
			except Exception as e:
				print(f"An error occurred while processing {filename}: {str(e)}")

		# self.dataprocessing_logger.info(f"{folder_path}文件夹转换完成,保存路径为{csv_path}")

# if __name__ == '__main__':
#     config_data = read_Yaml('config/config.yaml')
#     folder_path = config_data['DataProcess']['folder_path']
#     # csv_path = config_data['DataProcess']['csv_path']
#     # create_dirs(csv_path)  # 创建文件夹
#     data_name='Servodata_RSB30R1_RunIndex_182.txt.gz'
#     dataprocess = DataProcess(folder_path)
#     df=dataprocess.run(data_name)
#     print(df)
