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


# def sendMessage(host, queueName, message):
# 	message = json.dumps(message)
# 	# 创建连接和信道
# 	connection = pika.BlockingConnection(pika.ConnectionParameters(host=host))
# 	channel = connection.channel()
#
# 	# 声明队列表
# 	channel.queue_declare(queue=queueName)
#
# 	# 发送消息
# 	channel.basic_publish(exchange='',
# 	                      routing_key=queueName,
# 	                      body=message)
#
# 	print(f" [x] Sent '{message}' to '{queueName}'")
#
# 	# 关闭连接
# 	connection.close()


if __name__ == '__main__':
	# host = 'localhost'  # RabbitMQ服务器地址
	# queue_name = 'testQueue'  # 队列名称
	client = RabbitMQClientCl(host='localhost', port=5672, userName="guest", passWord="guest", queueName="testQueue")
	# 消息内容
	message = {
		"id": "TASK ID",
		"dataId": "111.txt",
		"eqpName": "device name",
		"servoTableName": "pdm_eqp_servo_7aews01",
		"traceTableName": "trace tablename",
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
