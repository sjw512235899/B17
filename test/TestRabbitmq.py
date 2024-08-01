#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/7/30 15:39
# @Author  : 
# @ProjectName :PyCharm
# @File    : TestRabbitmq.py
# @Description :
import json

import pika


def sendMessage(host, queueName, message):
	# 创建连接和信道
	connection = pika.BlockingConnection(pika.ConnectionParameters(host=host))
	channel = connection.channel()

	# 声明队列表
	channel.queue_declare(queue=queueName)

	# 发送消息
	channel.basic_publish(exchange='',
	                      routing_key=queueName,
	                      body=message)

	print(f" [x] Sent '{message}' to '{queueName}'")

	# 关闭连接
	connection.close()


if __name__ == '__main__':
	host = 'localhost'  # RabbitMQ服务器地址
	queue_name = 'testQueue'  # 队列名称
	message = json.dumps(list({"zjj", "wj"}))  # 消息内容

	sendMessage(host, queue_name, message)
