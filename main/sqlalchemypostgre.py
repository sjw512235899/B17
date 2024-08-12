#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/4/25 9:14
# @Author  : 
# @ProjectName :PyCharm
# @File    : sqlalchemypostgre.py
# @Description :postgre数据库文件

import datetime
from sqlalchemy import Column, String, Integer, DateTime, create_engine, Double, MetaData, Table
from sqlalchemy.orm import declarative_base

from main.tools import configData

"""连接到postgres"""
# 构建连接字符串
connectionString = (f'postgresql+psycopg2://{configData["Postgresql"]["username"]}:'
                    f'{configData["Postgresql"]["password"]}'
                    f'@{configData["Postgresql"]["host"]}:'
                    f'{configData["Postgresql"]["port"]}/{configData["Postgresql"]["database"]}')


# 创建引擎
# engine = create_engine(url=connectionString, echo=False)
# Base = declarative_base()


class ConnectionSql:
	"""
	数据库连接类
	"""

	def __init__(self, configData):
		self.configData = configData

	def connnOracle(self):
		# 连接到oracle数据库
		connectionString = (f'postgresql+psycopg2://{self.configData["Postgresql"]["username"]}:'
		                    f'{self.configData["Postgresql"]["password"]}'
		                    f'@{self.configData["Postgresql"]["host"]}:'
		                    f'{self.configData["Postgresql"]["port"]}/{self.configData["Postgresql"]["database"]}')
		engine = create_engine(url=connectionString, echo=False)
		Base = declarative_base()
		return engine, Base


engine, Base = ConnectionSql(configData).connnOracle()


# 定义changcheng_forecast_result表结构
class PdmEqpTrace(Base):
	"""
	trace表
	"""
	__tablename__ = 'PDM_EQP_TRACE'
	ID = Column(Integer, primary_key=True)
	EQP_NAME = Column(String(30))
	SERVO_ID = Column(String(255))
	NAME = Column(String(30))
	TRACE_TIME = Column(DateTime(6))
	STATE_ID = Column(Integer)
	STATE_TYPE = Column(String(10))
	PORT = Column(String(20))
	LAYER = Column(Integer)
	ARM = Column(String(20))
	SPEED_RATIO = Column(String(50))


class PdmEqpServo(Base):
	__table_args = {'extend_existing': True}

	ID = Column(Integer, primary_key=True)
	SERVO_ID = Column(String(40))
	TIME = Column(DateTime(6))
	X_S = Column(String(50))
	X_P = Column(String(50))
	X_T = Column(String(50))
	TH_S = Column(String(50))
	TH_P = Column(String(50))
	TH_T = Column(String(50))
	Z1_S = Column(String(50))
	Z1_P = Column(String(50))
	Z1_T = Column(String(50))

	Z2_S = Column(String(50))
	Z2_P = Column(String(50))
	Z2_T = Column(String(50))

	RR_S = Column(String(50))
	RR_P = Column(String(50))
	RR_T = Column(String(50))

	RL_S = Column(String(50))
	RL_P = Column(String(50))
	RL_T = Column(String(50))

	EQP_NAME = Column(String(30))

	X_PD = Column(String(30))
	TH_PD = Column(String(30))
	Z1_PD = Column(String(30))
	Z2_PD = Column(String(30))
	RR_PD = Column(String(30))
	RL_PD = Column(String(30))

	def loadTable(self, tableName):
		"""根据给定的表名动态加载表"""
		metadata = MetaData()

		tableNames = ["PDM_EQP_SERVO_1", "PDM_EQP_SERVO_2"]

		# 使用案例
		# for table_name in table_names:
		# 	dynamic_table = DynamicTable()
		# 	dynamic_table.load_table(table_name)
		#
		# 	# 执行查询
		# 	query = session.query(dynamic_table).all()
		# 	print(f"Data from {table_name}:")
		# 	for item in query:
		# 		print(item.id, item.name)

		self.__table__ = Table(tableName, metadata, autoload_with=engine)

# 创建表（如果尚未存在）
# Base.metadata.create_all(engine)


# if __name__ == '__main__':
#     Session = sessionmaker(bind=engine)
#     # 每次执行数据库操作的时候都需要创建一个session
#     session = Session()
#     # obj_table = TableRSB30R1()
#
#     tables = session.query(TableRSB30R1).filter(TableRSB30R1.devicename == 'RSB30R1',
#                                                 TableRSB30R1.filename == 'file1.txt').all()
#     # 获取TableRSB30R1类的所有列名
#     columns = [c.key for c in class_mapper(TableRSB30R1).columns]
#
#     # 将查询结果转换为字典列表
#     data = [row.__dict__ for row in tables]
#     # 从字典列表中构建DataFrame，去除 SQLAlchemy 相关的字段（如 '_sa_instance_state'）
#     data_frame = pd.DataFrame([row for row in data if row.pop('_sa_instance_state', None) is not None], columns=columns)
#
#     print(data_frame.head())
#     # for table in tables:
#     #     print(table.devicename)
#     # 提交事务
#     session.commit()
#     # 关闭session
#     session.close()
#     print('查询成功')
