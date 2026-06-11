import os
import numpy as np
import pandas as pd
import cufflinks as cf
from utils.tools import configData,LoggerManager
from SIPDM_V9 import SIPDM
from sqlalchemy.orm import sessionmaker
from utils.postgresql import engine, PdmEqpTrace, loadTable, ConnectionSql,pdm_eqp_threshold_config,pdm_eqp_diagnose_result
from collections import defaultdict




cf.set_config_file(offline=True)
device_name = 'FPHT12-OVEN-RB1'
logger = LoggerManager().logger
# Session = sessionmaker(bind=engine)
# session = Session()
# 查找阈值
# try:
#     threshold_axis = session.query(pdm_eqp_threshold_config).filter(
#         pdm_eqp_threshold_config.eqp_name == device_name).all()
#     dfthreshold_axis, _ = ConnectionSql.tabToDf(threshold_axis, pdm_eqp_threshold_config)
# except Exception as e:
#     logger.debug(f"threshold 报错: {e}")
def dataload(path):
    if path.endswith('.txt'):
        try:
            columns_list = ['time', 'rr_pd', 'rr_s', 'rl_pd', 'rl_s', 'z1_pd', 'z1_s', 'th_pd', 'th_s', 'x_pd', 'x_s',
                            'z2_pd',
                            'z2_s', 'rr_t', 'rl_t', 'z1_t', 'th_t', 'x_t', 'z2_t']

            usecols = [0, 2, 3, 5, 6, 8, 9, 11, 12, 14, 15, 17, 18, 25, 27, 29, 31, 33, 35]

            df_servodata = pd.read_csv(path, header=None, names=columns_list, usecols=usecols, parse_dates=['time'])
            return df_servodata
        except Exception as e:
            print(f"Error during data loading: {e}. Skipping file: {path}")
            return None


# trace文件消息队列里传进来
def search_trace(servodata_encode, trace_file_path):
    try:
        column_list = ['device', 'date', 'time', 'status_code', 'status_type', 'motion', 'port', 'layers',
                       'axis_r_type', 'action', 'speed', 'servodata_encode', 'empty1', 'empty2']
        df_trace = pd.read_csv(trace_file_path, sep=',', header=0, names=column_list, index_col=None, low_memory=False)
        collection_data = df_trace[df_trace['servodata_encode'] == servodata_encode]
        return collection_data
    except Exception as e:
        print(f"Error during trace search: {e}")
        return None


def search_trace_speed(collection_data):
    try:
        port = collection_data['port'].nunique()
        layers = collection_data['layers'].nunique()
        motion_2 = (collection_data['motion'].value_counts().get(2, 0)) // 2 + 1
        motion_12 = (collection_data['motion'].value_counts().get(12, 0)) // 2 + 1

        robot_speed = sum(collection_data['speed'].to_list()) // len(collection_data['speed'].to_list())
        robot_motion = f"在这段周期内Robot进行{motion_2}次取片，{motion_12}次放片，共经过{port}个Port口，在{layers}种不同层位置取放片"
        return robot_speed, robot_motion
    except Exception as e:
        print(f"Error during trace search: {e}")
        return None


def get_all_config(config, device_name):
    # 根据传入的device_name获取设备配置
    device_config = next((device for device in config['devices'] if device['device_name'] == device_name), None)

    return device_config



axis_name = ['RL']
# 测试文件
folder_path = r"D:\shuju\B17data\test"
axis_results = defaultdict(list)
T = []
device_config = get_all_config(configData, device_name)
SIPDM = SIPDM(device_config)
for filename in os.listdir(folder_path):
    if filename.endswith('.txt'):
        file_path = os.path.join(folder_path, filename)
        data_origin = dataload(file_path)  # 读取到原文件dataframe
        df_servodata = SIPDM.datacovert(data_origin)
        time = df_servodata.index[0]
        axis_vel_limit = [200, 200, 200, 200, 200, 200]
        print(file_path)
        for axis,scale,model,vel_limit in zip(axis_name,SIPDM.scale,SIPDM.CAEmodel,axis_vel_limit):
            ##预警模块
            df_axis = SIPDM.UnitSplit(df_servodata, f'Speed_{axis}', f'Torque_{axis}',vel_limit)
            if df_axis:
                feature_args = (df_axis, [f'Torque_{axis}'],5 ,50)
                feature_matrix = SIPDM.calculate_features(*feature_args)
                scaled_feature = SIPDM.scale_data(feature_matrix,scale)
                axis_prediction = SIPDM.test_data(scaled_feature, model)
                axis_results[axis].extend(axis_prediction)
                # result = max(axis_prediction)
                # axis_results[axis].append(result)
                # axis_results["T"].append(time)
for axis in  axis_name:
    yuzhi = SIPDM.calculate_threshold(axis_results[axis])
    with open("output.txt", "w") as file:
        file.write(f"{device_name}_{axis}: {yuzhi}\n")  # 使用 f-string 格式化

cc = pd.DataFrame(axis_results)
cc.set_index('T', inplace=True)
fig = cc.iplot(
    title="Plot of the first 18 columns",
    xTitle="Time",
    yTitle="Values",
    kind="line",
    asFigure=True,
)
fig.write_html(fr"D:\shuju\B17data\test1\{device_name}.html")