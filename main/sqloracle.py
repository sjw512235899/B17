#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/8/2 9:57
# @Author  :
# @ProjectName :PyCharm
# @File    : sqloracle.py
# @Description :  数据库 文件


import datetime
import pandas as pd
import cx_Oracle as cx


from tools import configData
from sqlalchemy.exc import NoSuchTableError
from sqlalchemy import create_engine, MetaData, Table, select
from sqlalchemy import Column, String, Integer, DateTime, create_engine, Double, MetaData, inspect
from sqlalchemy.orm import declarative_base, session, mapper, sessionmaker, class_mapper, registry

cx.init_oracle_client(lib_dir=configData['OracleClient']['positionzjj'])


class ConnectionSql:
    """
    数据库连接类
    """

    def __init__(self, configData):
        self.configData = configData

    def connnOracle(self):
        try:
            # 连接到oracle数据库
            dsn_tns = cx.makedsn(self.configData['OracleSql']['host'], self.configData['OracleSql']['port'],
                                 service_name=self.configData['OracleSql']['sid'])
            conn_string = f"oracle+cx_oracle://{self.configData['OracleSql']['username']}:{self.configData['OracleSql']['password']}@{dsn_tns}"

            engine = create_engine(url=conn_string, echo=False)
            Base = declarative_base()
            return engine, Base
        except:
            print("数据库连接失败")

    @staticmethod
    def tabToDf(tables, sqlCl):
        """

	    :param tables: 从数据库读出来的表
	    :return: df
	    """
        # 获取所有列名
        columns = [c.key for c in class_mapper(sqlCl).columns]
        # 将查询结果转换为字典列表
        data = [row.__dict__ for row in tables]
        # 从字典列表中构建DataFrame
        data_frame = pd.DataFrame([row for row in data if row.pop('_sa_instance_state', None) is not None],
                                  columns=columns)
        return data_frame, columns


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


class PdmEqpServo:
    pass


def loadTable(tableName):
    """根据给定的表名动态加载表"""
    metadata = MetaData()
    mapper_registry = registry()

    inspector = inspect(engine)
    tables = inspector.get_table_names()

    # 直接使用inspect模块获取表信息
    #inspect模块获取的列名可能是小写的，即使在数据库中它们是大写的。这可能是由于数据库驱动或连接配置导致的。
    columns = inspector.get_columns(tableName)
    primary_keys = [key.upper() for key in inspector.get_pk_constraint(tableName)['constrained_columns']]  # 转换主键列为大写

    # 创建表定义
    dynamicTable = Table(tableName, metadata,
                         *[Column(column['name'].upper(), column['type'], primary_key=(column['name'].upper() in primary_keys))
                           for column in columns],  # 将列名转换为大写
                         extend_existing=True)

    # 映射类到表
    mapper_registry.map_imperatively(PdmEqpServo, dynamicTable)

    # 打印表的列名
    print(f"Columns of {tableName}:")
    for column in columns:
        print(f"- {column['name'].upper()}")  # 将列名转换为大写
    return PdmEqpServo





if __name__ == '__main__':
    pass
