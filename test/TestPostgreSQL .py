#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/8/10 17:22
# @Author  : 
# @ProjectName :PyCharm
# @File    : TestPostgreSQL .py
# @Description
import pandas as pd
from utils.tools import configData
from sqlalchemy import Column, String, Integer, DateTime, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# 数据库连接字符串
username = configData['PostgreSql']['user']
password = configData['PostgreSql']['password']
host = configData['PostgreSql']['host']
port = configData['PostgreSql']['port']
dbname = configData['PostgreSql']['dbname']

# 连接到数据库
conn_string = f"postgresql://{username}:{password}@{host}:{port}/{dbname}"

# 创建数据库引擎
engine = create_engine(url=conn_string, echo=False)
Base = declarative_base()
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

# 创建表
Base.metadata.create_all(engine)




if __name__ == '__main__':
 Session = sessionmaker(bind=engine)
 session = Session()
 # 读取 CSV 文件
 csv_file_path = 'your_file.csv'
 df = pd.read_csv(csv_file_path)
 columns_to_keep = ['name', 'age', 'email']
 df = df[columns_to_keep]

 # 确保数据类型匹配
 df['age'] = df['age'].astype(int)  # 确保 'age' 列是整数类型
 # 将 DataFrame 写入 PostgreSQL 数据库中的表
 table_name = 'your_table_name'
 df.to_sql(table_name, engine, if_exists='replace', index=False)

 print(f"数据已成功写入表 {table_name}")
 # 提交会话
 session.commit()
 # 关闭会话
 session.close()


