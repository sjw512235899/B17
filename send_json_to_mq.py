import os
import json
import pika

# === 配置 ===
RABBIT_HOST = '10.3.5.144'      # RabbitMQ 地址
RABBIT_PORT = 5672             # 端口
QUEUE_NAME  = 'pdm_storck_diagnoseResult_to_server'     # 队列名称
FOLDER_PATH = r'C:\data\文件转换\文件转换\HKRobot2' # 包含 .json 的文件夹

# 建立连接
credentials = pika.PlainCredentials('sineva', 'sineva')
connection  = pika.BlockingConnection(
    pika.ConnectionParameters(host=RABBIT_HOST, port=RABBIT_PORT, credentials=credentials))
channel = connection.channel()

# 确保队列存在
channel.queue_declare(queue=QUEUE_NAME, durable=True)

# 递归遍历文件夹，发送 JSON 内容
for root, _, files in os.walk(FOLDER_PATH):
    for file in files:
        if file.endswith('.json'):
            full_path = os.path.join(root, file)
            with open(full_path, 'r', encoding='utf-8') as f:
                try:
                    payload = json.load(f)          # dict / list
                    message = json.dumps(payload)   # 转成字符串
                    channel.basic_publish(
                        exchange='',
                        routing_key=QUEUE_NAME,
                        body=message.encode('utf-8'),
                        properties=pika.BasicProperties(
                            delivery_mode=2  # 消息持久化
                        ))
                    print(f'已发送文件：{full_path}')
                except Exception as e:
                    print(f'文件解析失败：{full_path}，{e}')
connection.close()






