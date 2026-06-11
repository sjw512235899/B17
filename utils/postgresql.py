# -*- coding: UTF-8 -*-
import pandas as pd
from utils.tools import configData
from sqlalchemy import Column, String, Integer, DateTime, create_engine, MetaData, inspect, Table, PrimaryKeyConstraint
from sqlalchemy.orm import declarative_base, class_mapper, registry
from utils.tools import LoggerManager
import os

logger = LoggerManager().logger
class ConnectionSql:
    """
    数据库连接类
    """

    def __init__(self, configData):
        self.configData = configData

    def connPostgreSQL(self):
        try:
            username = self.configData['PostgreSql']['user']
            password = self.configData['PostgreSql']['password']
            host = self.configData['PostgreSql']['host']
            port = self.configData['PostgreSql']['port']
            dbname = self.configData['PostgreSql']['dbname']

            # 连接到数据库
            conn_string = f"postgresql://{username}:{password}@{host}:{port}/{dbname}"
            engine = create_engine(url=conn_string, echo=False)
            Base = declarative_base()
            return engine, Base
        except Exception as e:
            logger.info(f"[PID {os.getpid()}] 数据库连接失败：{e}")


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

engine, Base = ConnectionSql(configData).connPostgreSQL()



class PdmEqpTrace(Base):
    """
    trace表
    """
    # __tablename__ = 'PDM_EQP_TRACE'
    #
    # ID = Column(Integer, primary_key=True)
    # SERVO_ID = Column(String(255))
    # EQP_NAME = Column(String(30))
    # NAME = Column(String(30))
    # TRACE_TIME = Column(DateTime(6))
    # STATE_ID = Column(Integer)
    # STATE_TYPE = Column(String(10))
    # PORT = Column(String(20))
    # LAYER = Column(Integer)
    # ARM = Column(String(20))
    # SPEED_RATIO = Column(String(50))
    # ACTION = Column(String(20))
    __tablename__ = 'pdm_eqp_trace'

    id = Column(Integer, primary_key=True)
    servo_id = Column(String(255))
    eqp_name = Column(String(30))
    name = Column(String(30))
    trace_time = Column(DateTime)
    state_id = Column(Integer)
    state_type = Column(String(10))
    port = Column(String(20))
    layer = Column(Integer)
    arm = Column(String(20))
    speed_ratio = Column(String(50))
    action = Column(String(20))

class pdm_eqp_threshold_config(Base):
    __tablename__ = 'pdm_eqp_threshold_config'
    eqp_name = Column(String(100))
    key_name = Column(String(100))
    axis_threshold = Column(String(100))
    update_time = Column(DateTime)

    __table_args__ = (
        PrimaryKeyConstraint('eqp_name', 'key_name'),
    )

class pdm_eqp_diagnose_result(Base):
    __tablename__ = 'pdm_eqp_diagnose_result'
    data_id = Column(String(100))
    eqp_name = Column(String(100))
    algo_info = Column(String(100))
    key_name = Column(String(100))
    value = Column(String(100))
    result = Column(String(100))
    detail = Column(String(100))
    time =  Column(DateTime)
    feature =  Column(String(100))

    __table_args__ = (
        PrimaryKeyConstraint('eqp_name', 'data_id'),
    )

class PdmEqpServo:
    pass


def loadTable(tableName):
    """根据给定的表名动态加载表"""
    metadata = MetaData()
    mapper_registry = registry()

    inspector = inspect(engine)
    tables = inspector.get_table_names()

    # 直接使用inspect模块获取表信息
    # inspect模块获取的列名可能是小写的，即使在数据库中它们是大写的。这可能是由于数据库驱动或连接配置导致的。
    columns = inspector.get_columns(tableName)

    # 创建表定义
    # dynamicTable = Table(tableName, metadata,Column('servo_id', String(255), primary_key=True),
    #                      *[Column(column['name'].upper(), column['type'])
    #                        for column in columns],  # 将列名转换为大写
    dynamicTable=Table(tableName, metadata, Column('id', String(32), primary_key=True),
                       *[
                           Column(column['name'], column['type'])
                           for column in columns if column['name'] != 'id'  # 排除重复的 id 列
                       ], extend_existing=True)
    # 映射类到表
    mapper_registry.map_imperatively(PdmEqpServo, dynamicTable)

    # 打印表的列名
    # print(f"Columns of {tableName}:")
    # for column in columns:
        # print(f"- {column['name'].upper()}")  # 将列名转换为大写
    return PdmEqpServo

if __name__ == '__main__':
    pass