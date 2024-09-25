# -*- coding: UTF-8 -*-
# Copyright © 2021-2030 sineva.com.cn. All rights reserved.

"""
@desc: RabbitMQ工具

@author: sineva
@date: 2021/12/3 10:18
"""
import pika
from main.tools import configData


class RabbitMQUtils(object):
    @classmethod
    def create_rabbit(cls):
        """
        功能：创建Rabbit连接
        详情：
        :return:
        """
        credentials = pika.PlainCredentials(configData["RabbitmqCommunicationTest"]["userName"],
                                            configData["RabbitmqCommunicationTest"]["passWord"])
        paras = pika.ConnectionParameters(host=configData["RabbitmqCommunicationTest"]["host"],
                                          port=configData["RabbitmqCommunicationTest"]["port"],
                                          virtual_host='/',
                                          channel_max=2047,
                                          heartbeat=0,  # 没有心跳也不断开连接
                                          credentials=credentials)
        conn = pika.BlockingConnection(paras)
        return conn

    @classmethod
    def receive(cls, conn, rec_queue, on_message):
        """
        功能：建立消息监听、处理、发送的通道。
        详情：
        :param conn: Rabbit连接
        :param rec_queue: 接收数据队列
        :param process_func: 处理函数
        """
        channel = conn.channel()
        channel.basic_consume(queue=rec_queue, on_message_callback=on_message, auto_ack=True)

        channel.start_consuming()

    @classmethod
    def send(cls, conn, rep_queue, rep_msg):
        """
        功能：发送消息
        详情：
        :param conn: rabbit连接
        :param rep_queue: 发送消息的队列
        :param rep_msg: 发送的消息
        """
        try:
            channel = conn.channel()
            result = channel.basic_publish(exchange='',
                                           routing_key=rep_queue,
                                           body=rep_msg)
            # basic_publish 返回 None 或者 异常，这里检查是否成功
            success = True if result is None else False
            print("消息发送成功")
        except Exception as e:
            print(f"Failed to send message: {e}")
            success = False
        finally:
            return success

    @classmethod
    def close(cls, conn):
        """
        功能：关闭连接
        :param conn:
        """
        channel = conn.channel()
        # 关闭通道
        channel.close()
