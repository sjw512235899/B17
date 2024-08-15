import os
import time
import json
import yaml
import torch
import psycopg2
import scipy.stats
import numpy as np
import pandas as pd
from datetime import datetime
from main.tools import configData

class MyHandler():
    def __init__(self, device_config):
        super(MyHandler, self).__init__()
        self.device_name = device_config.get('device_name')
        self.positive_vectors = [np.load(device_config[key]) for key in device_config if key.startswith('positive_vector_')]
        self.threshold = device_config['threshold_max']
        self.threshold_axis = device_config['threshold_axis']

    def on_created(self, df_servodata, robot_speed):

        scale = robot_speed / 100

        positive_x = self.matrix_normalization(self.positive_vectors[0] * scale)
        positive_th = self.matrix_normalization(self.positive_vectors[1] * scale)
        positive_rr = self.matrix_normalization(self.positive_vectors[2] * scale)
        positive_rl = self.matrix_normalization(self.positive_vectors[3] * scale)
        positive_z1 = self.matrix_normalization(self.positive_vectors[4] * scale)
        positive_z2 = self.matrix_normalization(self.positive_vectors[5] * scale)

        # Extract features for X axis
        feature_args_x = (df_servodata, ['Speed_X', 'Torque_X', 'PositionError_X'])
        feature_matrix_x = self.calculate_features(*feature_args_x)
        feature_x = self.matrix_normalization(feature_matrix_x)

        # Extract features for TH axis
        feature_args_th = (df_servodata, ['Speed_TH', 'Torque_TH', 'PositionError_TH'])
        feature_matrix_th = self.calculate_features(*feature_args_th)
        feature_th = self.matrix_normalization(feature_matrix_th)

        # Extract features for RL axis
        feature_args_rl = (df_servodata, ['Speed_RL', 'Torque_RL', 'PositionError_RL'])
        feature_matrix_rl = self.calculate_features(*feature_args_rl)
        feature_rl = self.matrix_normalization(feature_matrix_rl)

        # Extract features for RR axis
        feature_args_rr = (df_servodata, ['Speed_RR', 'Torque_RR', 'PositionError_RR'])
        feature_matrix_rr = self.calculate_features(*feature_args_rr)
        feature_rr = self.matrix_normalization(feature_matrix_rr)

        # Extract features for Z1 axis
        feature_args_z1 = (df_servodata, ['Speed_Z1', 'Torque_Z1', 'PositionError_Z1'])
        feature_matrix_z1 = self.calculate_features(*feature_args_z1)
        feature_z1 = self.matrix_normalization(feature_matrix_z1)

        # Extract features for Z2 axis
        feature_args_z2 = (df_servodata, ['Speed_Z2', 'Torque_Z2', 'PositionError_Z2'])
        feature_matrix_z2 = self.calculate_features(*feature_args_z2)
        feature_z2 = self.matrix_normalization(feature_matrix_z2)
        # print(f"Servodata文件 {event.src_path} 已完成特征提取")
        try:
                prediction_x = self.obtain_score(feature_x, positive_x, distance_type='mse')
                prediction_th = self.obtain_score(feature_th, positive_th, distance_type='mse')
                prediction_rr = self.obtain_score(feature_rr, positive_rr, distance_type='mse')
                prediction_rl = self.obtain_score(feature_rl, positive_rl, distance_type='mse')
                prediction_z1 = self.obtain_score(feature_z1, positive_z1, distance_type='mse')
                prediction_z2 = self.obtain_score(feature_z2, positive_z2, distance_type='mse')

                # Formatted predictions
                prediction_axis_list = [prediction_x, prediction_rr, prediction_rl, prediction_th, prediction_z1,
                                            prediction_z2]
                formatted_prediction_axis_list = ["{:.6f}".format(value) for value in prediction_axis_list]

                # Device status prediction
                status_drec = {'设备正常': 0, '设备异常': 1, '设备故障': 2}
                un_status_derc = {0: '设备正常', 1: '设备异常', 2: '设备故障'}
                diagnostic_x = self.diagnostic_output(prediction_x, 'threshold_axisX')
                diagnostic_th = self.diagnostic_output(prediction_th, 'threshold_axisTH')
                diagnostic_rr = self.diagnostic_output(prediction_rr, 'threshold_axisRR')
                diagnostic_rl = self.diagnostic_output(prediction_rl, 'threshold_axisRL')
                diagnostic_z1 = self.diagnostic_output(prediction_z1, 'threshold_axisZ1')
                diagnostic_z2 = self.diagnostic_output(prediction_z2, 'threshold_axisZ2')

                diagnostics_axis_list = [diagnostic_x, diagnostic_rr, diagnostic_rl,
                                             diagnostic_th, diagnostic_z1, diagnostic_z2]

                diagnostics_score = max([status_drec[item] for item in diagnostics_axis_list])
                robot_threshold = self.threshold
                threshold_axis = self.threshold_axis


                # 设备状态字典
                status_drec = {'设备正常': 0, '设备异常': 1, '设备故障': 2}

                # 构建诊断结果列表
                algo_results = []

                # 遍历每个轴的诊断结果
                for axis, diagnostic in zip(['X', 'TH', 'RR', 'RL', 'Z1', 'Z2'], diagnostics_axis_list):
                    range_key = threshold_axis[f"threshold_axis{axis}"]
                    algo_results.append({
                        "key": axis,
                        "value": "{:.6f}".format(prediction_axis_list[diagnostics_axis_list.index(diagnostic)]),
                        "range": range_key,  # 使用对应轴的阈值
                        "result": status_drec[diagnostic],
                        "detail": f"{axis}轴抖动过大" if status_drec[diagnostic] == 0 else ""
                    })

                return algo_results

        except Exception as e:
            print(f"模型推理或数据库写入期间发生错误: {e}")
            return

    def diagnostic_output(self, score, axis_name):
        if float(score) <= float(self.threshold_axis[axis_name]):
            prediction_robot = '设备正常'
        elif float(self.threshold_axis[axis_name]) < float(score) < float(self.threshold):
            prediction_robot = '设备异常'
        else:
            prediction_robot = '设备故障'

        return prediction_robot

    @staticmethod
    def calculate_features(dataframe, feature_axis):
        feature_matrix = []
        for feature_name in feature_axis:
            signal = dataframe[feature_name].values
            max_value = np.max(signal)
            min_value = np.min(signal)
            peak_to_peak = np.ptp(signal)
            rms = np.sqrt(np.mean(np.square(signal)))
            abs_mean = np.mean(np.abs(signal))
            kurtosis = scipy.stats.kurtosis(signal)
            skewness = scipy.stats.skew(signal)
            freq_result = np.fft.fft(signal)
            freqs = np.fft.fftfreq(len(signal), 1 / 125)
            freq_amp_mean = np.mean(np.abs(freq_result))
            kurtosis_freq = scipy.stats.kurtosis(np.abs(freq_result))
            max_power_freq = freqs[np.argmax(np.abs(freq_result))]
            feature_axis_list = [max_value, min_value, peak_to_peak, rms, abs_mean, kurtosis,
                                 skewness, freq_amp_mean, kurtosis_freq, max_power_freq]
            feature_matrix.append(feature_axis_list)
        feature_matrix_np = np.array(feature_matrix, dtype='float32')
        return feature_matrix_np

    @staticmethod
    def matrix_normalization(feature_matrix):
        feature_matrix_tensor = torch.tensor(feature_matrix, dtype=torch.float32)
        max_digits = torch.ceil(torch.log10(torch.abs(feature_matrix_tensor).max(dim=0).values.abs()))
        digits_matrix = 10 ** max_digits
        normalized_feature_matrix = (feature_matrix_tensor.clone().detach() / digits_matrix)
        return normalized_feature_matrix

    @staticmethod
    def obtain_score(feature_vector, positive_vector, distance_type='mse'):
        if distance_type == 'euclidean':
            return torch.sqrt(torch.sum((feature_vector - positive_vector) ** 2))
        elif distance_type == 'manhattan':
            return torch.sum(torch.abs(feature_vector - positive_vector))
        elif distance_type == 'mse':
            mse = torch.nn.MSELoss()
            return mse(feature_vector.squeeze(0), positive_vector)
        elif distance_type == 'cosine':
            dot_product = torch.sum(feature_vector * positive_vector)
            magnitude1 = torch.sqrt(torch.sum(feature_vector ** 2))
            magnitude2 = torch.sqrt(torch.sum(positive_vector ** 2))
            similarity = dot_product / (magnitude1 * magnitude2)
            return 1 - similarity
        else:
            raise ValueError("无效的距离类型!支持的类型: 'euclidean', 'manhattan', 'mse', 'cosine'")




if __name__ == '__main__':

    #传入进来的是带表头的dataframe
    def dataload(path):
        if path.endswith('.txt'):
            try:
                columns_list = ['Time', 'PositionError_RR', 'Speed_RR', 'PositionError_RL', 'Speed_RL',
                            'PositionError_Z1', 'Speed_Z1', 'PositionError_TH', 'Speed_TH',
                            'PositionError_X', 'Speed_X', 'PositionError_Z2', 'Speed_Z2',
                            'Torque_RR', 'Torque_RL', 'Torque_Z1', 'Torque_TH', 'Torque_X', 'Torque_Z2']

                usecols = [0, 2, 3, 5, 6, 8, 9, 11, 12, 14, 15, 17, 18, 25, 27, 29, 31, 33, 35]

                df_servodata = pd.read_csv(path, header=None, names=columns_list, usecols=usecols, parse_dates=['Time'])
                df_servodata.set_index('Time', inplace=True)
                return df_servodata
            except Exception as e:
                print(f"Error during data loading: {e}. Skipping file: {path}")
                return None


    #trace文件消息队列里传进来
    def search_trace(servodata_encode, trace_file_path):
        try:
            column_list = ['device', 'date', 'time', 'status_code', 'status_type', 'motion', 'port', 'layers',
                           'axis_r_type', 'action', 'speed', 'servodata_encode', 'empty1', 'empty2']
            df_trace = pd.read_csv(trace_file_path, sep=',', header=0, names=column_list, index_col=None)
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


    # 测试文件
    data_path = r"D:\Jupyter\10.B17\start\code\test_pmb/FPHT02-OVEN-RB1+ServoData_00_20240318_025041_1201240601_1201240801_8c0866ea05034644bb529045aa0e711b.txt"
    trace_file_path = r"D:\Jupyter\10.B17\start\code\test_pmbo/#FPHT02-OVEN-RB1+Trace.csv"
    device_name = 'IN01'
    data_origin = dataload(data_path)#读取到原文件dataframe
    servodata_name = os.path.basename(data_path)
    trace_data = search_trace(servodata_name[-36: -4], trace_file_path)#读取到trace文件
    robot_speed, robot_motion = search_trace_speed(trace_data)

    def get_all_config(config, device_name):
        # 根据传入的device_name获取设备配置
        device_config = next((device for device in config['devices'] if device['device_name'] == device_name), None)

        return device_config

    # 使用列表推导式查找字典中 device_name 为 'IN01' 的字典项
    device_config = get_all_config(configData, device_name)

    # 创建MyHandler实例并传入配置信息
    handler = MyHandler(device_config)
    prediction = handler.on_created(data_origin, robot_speed)
    print("诊断结果", prediction)


    # 使用示例
    test = 1








