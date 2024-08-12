#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/8/10 17:22
# @Author  : 
# @ProjectName :PyCharm
# @File    : connoracle.py
# @Description
import cx_Oracle as oracle

#
# def main():
# 	# cx_Oracle.connect("用户名 /  密码@ Oracle服务器IP  /  Oracle的SERVICE_NAME")
# 	db = oracle.connect('SINEVA/sineva@10.3.5.144:1521/pdb')  # 换成自己远程要连的库
# 	c = db.cursor()  # 获取cursor
# 	x = c.execute("SELECT * FROM PDM_EQP_TRACE")  # 使用cursor进行各种查询操作
#
# 	rows = c.fetchall()
# 	for row in rows:
# 		for v in row:
# 			print(v)
# 	c.close()  # 关闭cursor
# 	db.close()  # 关闭连接
#
#
# if __name__ == '__main__':
# 	main()


"""  """
import pandas as pd
import cx_Oracle as cx
from sqlalchemy import create_engine


import pandas as pd
import cx_Oracle as cx
from sqlalchemy import create_engine


def visitOracle(sql):
    # 数据库连接信息
    dsn_tns = cx.makedsn('10.3.5.144', '1521', service_name='pdb')
    conn = f'oracle+cx_oracle://{"SINEVA"}:{"sineva"}@{dsn_tns}'
    # 创建数据库引擎
    engine = create_engine(conn)
    # 使用pandas的read_sql_query方法执行查询并获取结果
    df = pd.read_sql_query(sql, con=engine)
    # 关闭数据库连接
    engine.dispose()
    return df


# 诊疗记录
sql = "SELECT * FROM PDM_EQP_TRACE"
df = visitOracle(sql)
print(df)
