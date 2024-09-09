#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/7/30 15:39
# @Author  : 
# @ProjectName :PyCharm
# @File    : TestRabbitmq.py
# @Description : 发送rabbitmq消息
import json
import pika

from main.rabbitconn import RabbitMQClientCl


if __name__ == '__main__':
	# host = 'localhost'  # RabbitMQ服务器地址
	# queue_name = 'testQueue'  # 队列名称
	client = RabbitMQClientCl(host='localhost', port=5672, userName="guest", passWord="guest", queueName="diagnose_task_to_algorithm")
	# 消息内容
	message = {
		"id": "TASK ID",
		"dataId": "8c0866ea05034644bb529045aa0e711b",
		"eqpName": "7AEWS01",
		"servoTableName": "PDM_EQP_SERVO_7AEWS01",
		"traceTableName": "PDM_EQP_TRACE",
		"algo": [
			{
				"id": "algname_edition_release date",
				"key": "X",
				"value": "",
				"range": "30",  # 参考范围
				"result": "",
				"detail": ""
			}
		]
	}

	client.send_message(message)
