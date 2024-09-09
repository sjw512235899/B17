#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/8/5 16:49
# @Author  : 
# @ProjectName :PyCharm
# @File    : rabbitconn.py
# @Description : rabbitmq 类
import pika
import json


# from main.app import logger


class RabbitMQClientCl:
	def __init__(self, host, port, userName, passWord, queueName):
		self.host = host
		self.port = port
		self.userName = userName
		self.passWord = passWord
		self.queueName = queueName
		self.connection = None
		self.channel = None

		# 建立连接并打开通道
		self._connect()

	def _connect(self):
		parameters = pika.ConnectionParameters(host=self.host, port=self.port, virtual_host='/', heartbeat=0,
		                                       credentials=pika.PlainCredentials(
			                                       username=self.userName,
			                                       password=self.passWord
		                                       ))
		self.connection = pika.BlockingConnection(parameters)
		self.channel = self.connection.channel()
		# 默认是False，但是后端那边是True。防止消息没消费丢失。
		self.channel.queue_declare(queue=self.queueName, durable=True)
		#self.channel.queue_declare(queue=self.queueName)

	def send_message(self, message):
		if not isinstance(message, str):
			message = json.dumps(message)
		self.channel.basic_publish(exchange='',
		                           routing_key=self.queueName,
		                           body=message)
		print(f" Send '{message}'")

	def receive_messages(self, callback):
		def onRequestWrapper(ch, method, props, body):
			try:
				response = callback(body)
				ch.basic_ack(delivery_tag=method.delivery_tag)  # 显式确认消息
			except Exception as e:
				print(f"Error processing message: {e}")
				ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)  # 如果出错则拒绝消息，不重新排队

		self.channel.basic_qos(prefetch_count=1)  # 设置qos为1，消费者一次只能接收一条消息
		self.channel.basic_consume(queue=self.queueName,
		                           on_message_callback=onRequestWrapper)
		print(" [*] Waiting for messages. To exit press CTRL+C")
		self.channel.start_consuming()  # 启动消费者，开始监听队列并处理消息

	@staticmethod
	def on_request(ch, method, props, body, callback):
		"""
		ch:消息传递所使用的通道
		methed:包含递送信息的方法帧
		props：包含头部信息（如关联ID）的基本属性对象
		body:消息正文
		"""
		response = callback(body)
		# 发送一个确认消息给RabbitMQ，表示已经成功处理了这条消息。delivery_tag 是方法帧 method 中的一个属性，用来标识特定的消息。
		ch.basic_ack(delivery_tag=method.delivery_tag)
		if response is not None:
			ch.basic_publish(exchange='',  # 空字符串，表示默认交换机
			                 routing_key=str(props.reply_to),  # 发送者指定的路由键，用于将响应发送回正确的队列
			                 properties=pika.BasicProperties(correlation_id=props.correlation_id),  # 匹配请求和响应
			                 body=str(response))  # 要发送的响应内容，转换为字符串形式
		return response

	def closeConnection(self):
		self.connection.close()

	# 示例用法
	@staticmethod
	def handleMessage(body):
		print(f"Received: {body.decode()}")
		return body.decode()


if __name__ == "__main__":
	client = RabbitMQClientCl(host='localhost', port=5672, userName="guest", passWord="guest", queueName="testQueue")

	# 发送消息
	message1 = {
		"id": "1",
		"dataId": "servo data id",
		"eqpName": "device name",
		"servoTableName": "servo tablename",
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

	message2 = {
		"id": "2",
		"dataId": "servo data id",
		"eqpName": "device name",
		"servoTableName": "servo tablename",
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
	message3 = {
		"id": "3",
		"dataId": "servo data id",
		"eqpName": "device name",
		"servoTableName": "servo tablename",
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
	for message in [message1, message2, message3]:
		client.send_message(message)
	# 接收消息
	client.receive_messages(client.handleMessage)

# 不要忘记关闭连接
# 注意：这里通常不会调用close_connection，因为程序会一直运行直到用户中断
# client.close_connection()
