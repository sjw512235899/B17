#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/7/30 15:39
# @Author  : 
# @ProjectName :PyCharm
# @File    : TestRabbitmq.py
# @Description : 发送rabbitmq消息
import json
import pika
from utils.rabbitconn import RabbitMQClientCl


if __name__ == '__main__':
	# host = 'localhost'  # RabbitMQ服务器地址
	# queue_name = 'testQueue'  # 队列名称
	client = RabbitMQClientCl(host='1.94.243.4', port=5672, userName="sineva", passWord="sineva", queueName="diagnose_task_to_algorithm")

	# 消息内容
	for i in range(1):
		message = {
			"id": "TASK ID",
			"dataId": "012daa81e1d941a2b359195f898d0c8c",
			"eqpName": "FPHT02-OVEN-RB1",
			"servoTableName": "pdm_eqp_servo_fpht02_oven_rb1",
			"traceTableName": "pdm_eqp_trace",
			"algo": [
				{
					"id": "algname_edition_release date",
					"key": "X",
					"value": "",
					"range": "0.1",
					"result": "",
					"detail": ""
				},
		        {
					"id": "algname_edition_release date",
					"key": "TH",
					"value": "",
					"range": "0.1",
					"result": "",
					"detail": ""
				},
				{
					"id": "algname_edition_release date",
					"key": "RR",
					"value": "",
					"range": "0.1",
					"result": "",
					"detail": ""
				},
				{
					"id": "algname_edition_release date",
					"key": "RL",
					"value": "",
					"range": "0.1",
					"result": "",
					"detail": ""
				},
				{
					"id": "algname_edition_release date",
					"key": "Z1",
					"value": "",
					"range": "0.1",
					"result": "",
					"detail": ""
				},
				{
					"id": "algname_edition_release date",
					"key": "Z2",
					"value": "",
					"range": "0.1",
					"result": "",
					"detail": ""
				},

			]
		}

		client.send_message(message)
		print('发送成功')
