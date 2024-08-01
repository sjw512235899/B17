#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/4/25 9:14
# @Author  : 
# @ProjectName :PyCharm
# @File    : sqlalchemypostgre.py
# @Description :postgre数据库文件

import datetime
from sqlalchemy import Column, String, Integer, DateTime, create_engine, Double
from sqlalchemy.orm import declarative_base

from main.Tools import configData

"""连接到postgres"""
# 构建连接字符串
connectionString = (f'postgresql+psycopg2://{configData["Postgresql"]["username"]}:'
                     f'{configData["Postgresql"]["password"]}'
                     f'@{configData["Postgresql"]["host"]}:'
                     f'{configData["Postgresql"]["port"]}/{configData["Postgresql"]["database"]}')

# 创建引擎
engine = create_engine(url=connectionString, echo=False)
Base = declarative_base()


# 定义changcheng_forecast_result表结构
class PredictionByPostgre(Base):
    __tablename__ = 'changcheng_forcast_result'

    id = Column(Integer, primary_key=True)
    devicename = Column(String(255))
    axisname = Column(String(255))
    thresholdset = Column(String(255))
    thresholdrealtime = Column(String(255))
    runtime = Column(DateTime)
    predictedstate = Column(String(255))
    createtime = Column(DateTime)
    filename = Column(String(255))

    # 新增字段
    speed_max = Column(Double(255))
    speed_rms = Column(Double(255))
    speed_kur = Column(Double(255))
    torque_max = Column(Double(255))
    torque_rms = Column(Double(255))
    torque_kur = Column(Double(255))
    position_max = Column(Double(255))
    position_rms = Column(Double(255))
    position_kur = Column(Double(255))

    # __table_args__ = {'extend_existing': True}

    def __init__(self, devicename=None, axisname=None, thresholdset=None, thresholdrealtime=None, runtime=None,
                 predictedstate=None, createtime=None, filename=None,
                 speedmax=None, speedrms=None, speedkur=None,
                 torquemax=None, torquerms=None, torquekur=None,
                 positionmax=None, positionrms=None, positionkur=None):
        self.createtime = createtime if createtime is not None else datetime.datetime.now()
        self.predictedstate = predictedstate
        self.runtime = runtime
        self.thresholdrealtime = thresholdrealtime
        self.axisname = axisname
        self.devicename = devicename
        self.thresholdset = thresholdset
        self.filename = filename

        self.speedmax = speedmax
        self.speedrms = speedrms
        self.speedkur = speedkur
        self.torquemax = torquemax
        self.torquerms = torquerms
        self.torquekur = torquekur
        self.positionmax = positionmax
        self.positionrms = positionrms
        self.positionkur = positionkur


# 定义changchengrsb_30r1 表结构
class TableRSB30R1(Base):
    __tablename__ = 'changcheng_rsb30r1'

    eventtime = Column(String, primary_key=True)  # 数据发生时间
    speed = Column(String)
    torque = Column(String)
    position = Column(String)
    filename = Column(String)
    createtime = Column(DateTime)
    devicename = Column(String)


# 定义changchengrsb_60r5 表结构
class TableRSB60R5(Base):
    __tablename__ = 'changcheng_rsb011222'

    eventtime = Column(String, primary_key=True)  # 数据发生时间
    speed = Column(String)
    torque = Column(String)
    position = Column(String)
    filename = Column(String)
    createtime = Column(DateTime)
    devicename = Column(String)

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
