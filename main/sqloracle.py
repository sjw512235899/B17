#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/8/2 9:57
# @Author  : 
# @ProjectName :PyCharm
# @File    : sqloracle.py
# @Description :  数据库 文件


import datetime
from sqlalchemy import Column, String, Integer, DateTime, create_engine, Double, MetaData
from sqlalchemy.orm import declarative_base, session, mapper, sessionmaker

from main.tools import configData
from sqlalchemy import create_engine, MetaData, Table, select
import cx_Oracle

cx_Oracle.init_oracle_client(lib_dir=r"D:\SoftWare\instantclient-basic-windows.x64-11.2.0.4.0\instantclient_11_2")


# connectionString = (f'oracle+cx_oracle://{configData["OracleSql"]["username"]}:{configData["OracleSql"]["password"]}'
#                     f'@{configData["OracleSql"]["host"]}/{configData["OracleSql"]["servicename"]}')


class ConnectionSql:
	"""
    数据库连接类
    """

	def __init__(self, configData):
		self.configData = configData

	def connnOracle(self):
		# 连接到oracle数据库
		connectionString = (
			f"oracle+cx_oracle://{configData['OracleSql']['username']}:{configData['OracleSql']['password']}"
			f"@{configData['OracleSql']['host']}:{configData['OracleSql']['port']}"
			f"/{configData['OracleSql']['servicename']}")
		engine = create_engine(url=connectionString, echo=True)  #echo=False不打印sql调试信息
		Base = declarative_base()
		return engine, Base


engine, Base = ConnectionSql(configData).connnOracle()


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
	ACTION = Column(String(20))


class PdmEqpServo(Base):
	# __table_args = {'extend_existing': True}
	__tablename__ = "PDM_EQP_SERVO_7AEWS01"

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


def loadTable(tableName):
	"""根据给定的表名动态加载表"""
	metadata = MetaData()
	# 动态创建表
	dynamicTable = Table(tableName, metadata, autoload_with=engine)
	mapper(PdmEqpServo, dynamicTable)

	class DynamicModel:
		pass

	mapper(DynamicModel, dynamicTable)
	return DynamicModel


if __name__ == '__main__':
	Session = sessionmaker(bind=engine)
	session = Session()
	traceData = session.query(PdmEqpTrace).filter(PdmEqpTrace.SERVO_ID == '111.txt').all()
