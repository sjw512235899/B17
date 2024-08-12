# B7DeployCodes

B7算法部署代码

1. 算法监听pdm_task，读取数据。
2. 设备发生异常时，需要通过mq发送pdm_task_result和pdm_eqp_alarm 两条消息。
3. 算法发生异常时，通过mq发送异常消息给java，结合pdm_sys_alarm。

pdm_task = {
    "id": "任务ID",
    "dataId": "servo data id",
    "eqpName": "设备名称", 
    "servoTableName":"servo表名",
    "traceTableName" :"trace表名"
    "algo": [
        {
          "id": "算法名_版本_发布日期",
          "key": "X",  # 轴名
          "value": "",  # 诊断值
          "range": "30", # 诊断值参考范围
          "result": "",  # 0：正常  1：异常  2：故障
          "detail": ""   # 故障详情。例如:X轴抖动过大
        }
    ]
}

pdm_task_result = {
    "id": "任务ID",
    "state": "finished"
    "dataId": "servo data id", #
    "eqpName": "设备名称",  #
    "eqpType": "设备类型",  # 不用传
    "executor": "AIgoSvr-01",   #flask服务名
    "startTime": "2024-07-23 10:20:30",  #
    "endTime": "2024-07-23 10:20:30"   #
    "result": "故障" # 整台设备
    "algo": [
        {
          "id": "算法名_版本_发布日期",  # 
          "key": "X", #轴名  （算法给）
          "value": "45",  # 算法诊断值  （算法给）
          "range": "30", # 参考范围  （数据库传）
          "result": "故障", # 0：正常  1：异常  2：故障 
          "detail": "X轴xxx波动过大" # 
        }
    ]
}

