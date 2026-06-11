#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/8/5 16:49
# @Author  : 
# @ProjectName :PyCharm
# @File    : rabbitconn.py
# @Description : rabbitmq 类
import time
import pika
import json
from pika.exceptions import AMQPConnectionError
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
        try:
            parameters = pika.ConnectionParameters(
                host=self.host,
                port=self.port,
                virtual_host='/',
                heartbeat=0,
                credentials=pika.PlainCredentials(username=self.userName, password=self.passWord)
            )
            self.connection = pika.BlockingConnection(parameters)
            self.channel = self.connection.channel()
            self.channel.queue_declare(queue=self.queueName, durable=True)
        except pika.exceptions.AMQPConnectionError as e:
            print(f"连接错误: {e}")
            time.sleep(5)  # 等待5秒后重新连接
            self._connect()

    def send_message(self, message):
        if not isinstance(message, str):
            message = json.dumps(message)
        try:
            self.channel.basic_publish(exchange='', routing_key=self.queueName, body=message)
            print(f" Send '{message}'")
        except pika.exceptions.AMQPConnectionError as e:
            print(f"发送消息失败: {e}")
            self._connect()
            self.send_message(message)  # 重新发送消息

    def receive_messages(self, callback):
        def onRequestWrapper(ch, method, props, body):
            try:
                response = callback(body)
                ch.basic_ack(delivery_tag=method.delivery_tag)  # 显式确认消息
            except Exception as e:
                print(f"处理消息时出错: {e}")
                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)  # 如果出错则拒绝消息，不重新排队

        while True:  # 使用一个while循环来不断尝试消费消息
            try:
                self.channel.basic_qos(prefetch_count=1)
                self.channel.basic_consume(queue=self.queueName, on_message_callback=onRequestWrapper)
                self.channel.start_consuming()  # 启动消费者，开始监听队列并处理消息
            except pika.exceptions.AMQPConnectionError as e:
                print(f"连接丢失，正在尝试重连: {e}")
                self._connect()
            except Exception as e:
                print(f"消费消息时发生异常: {e}")
                break

    def closeConnection(self):
        if self.connection:
            self.connection.close()

    @staticmethod
    def handleMessage(body):
        print(f"Received: {body.decode()}")
        return body.decode()


if __name__ == "__main__":
    client = RabbitMQClientCl(host='localhost', port=5672, userName="guest", passWord="guest", queueName="testQueue")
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
