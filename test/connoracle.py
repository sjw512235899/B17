#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/8/10 17:22
# @Author  : 
# @ProjectName :PyCharm
# @File    : connoracle.py
# @Description

import cx_Oracle
# cx_Oracle.init_oracle_client(lib_dir=r"D:\SoftWare\instantclient-basic-windows.x64-11.2.0.4.0\instantclient_11_2")
#
# dsn = cx_Oracle.makedsn('10.3.5.144', '1521', service_name='SID')
# connection = cx_Oracle.connect(user='SINEVA', password='sineva', dsn=dsn)

# import cx_Oracle


# if __name__ == "__main__":
#     con = cx_Oracle.connect('SINEVA', 'sineva', '10.3.5.144:1521/SID')  # 创建连接
#     cursor = con.cursor()  # 创建游标
#     cursor.execute("select * from PDB_EQP_TRACE")  # 执行sql语句
#     data = cursor.fetchone()  # 获取一条数据
#     print(data)  # 打印数据
#     cursor.close()  # 关闭游标
#     con.close()  # 关闭数据库连接
import oracledb

# 定义连接字符串
dsn = oracledb.makedsn("10.3.5.144", 1521, service_name="SID")

# 用户名和密码
username = "SINEVA"
password = "sineva"

try:
    # 建立连接
    connection = oracledb.connect(user=username, password=password, dsn=dsn)

    # 创建游标
    cursor = connection.cursor()

    # 执行 SQL 查询
    cursor.execute("SELECT * FROM PDM_EQP_TRACE")

    # 获取查询结果
    rows = cursor.fetchall()

    # 输出查询结果
    for row in rows:
        print(row)

except oracledb.DatabaseError as e:
    error, = e.args
    print(f"Error occurred: {error.message}")
#
# finally:
#     # 关闭游标和连接
#     if cursor:
#         cursor.close()
#     if connection:
#         connection.close()