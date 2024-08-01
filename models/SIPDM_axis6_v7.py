# SIPDM_V5.0

import os
import time
import json
import scipy
import torch
import psycopg2
import numpy as np
import pandas as pd
from datetime import datetime
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler


class MyHandler(FileSystemEventHandler):
    def __init__(self, config):
        super(MyHandler, self).__init__()
        self.device_name = config.get('device_name')
        self.trace_file_path = config.get('trace_file_path')
        self.db_params = config.get('db_params')
        self.model_x = config.get('model_x')
        self.model_th = config.get('model_th')
        self.model_rr = config.get('model_rr')
        self.model_rl = config.get('model_rl')
        self.model_z1 = config.get('model_z1')
        self.model_z2 = config.get('model_z2')
        self.positive_vectors = [
            config.get('positive_vector_x'),
            config.get('positive_vector_th'),
            config.get('positive_vector_rr'),
            config.get('positive_vector_rl'),
            config.get('positive_vector_z1'),
            config.get('positive_vector_z2')
        ]
        self.threshold = config.get('threshold_max')
        self.threshold_axis = config.get('threshold_axis')
        self.model_module = config.get('model_module')

    def on_created(self, event):
        if event.is_directory:
            return
        if "servodata" in event.src_path.lower() and event.src_path.lower().endswith('.txt'):
            # print(f"Servodata文件 {event.src_path} 已创建")
            # print("====监控等待====")
            time.sleep(182)
            # 加载文件
            if os.path.exists(event.src_path):
                df_servodata = self.dataload(event.src_path)
                if df_servodata is None:
                    print(f"Servodata文件 {event.src_path} 加载失败，跳过后续处理步骤")
                    return
                print(f"Servodata文件 {event.src_path} 已加载")
                servodata_name = os.path.basename(event.src_path)
                trace_result = self.search_trace(servodata_name[-36: -4])
                if trace_result is None:
                    print(f"Servodata文件 {event.src_path} 查询trace信息失败，跳过后续处理步骤")
                    return
                robot_speed, robot_motion = trace_result
                scale = robot_speed / 100

                positive_x = self.matrix_normalization(np.load(self.positive_vectors[0]) * scale)
                positive_th = self.matrix_normalization(np.load(self.positive_vectors[1]) * scale)
                positive_rr = self.matrix_normalization(np.load(self.positive_vectors[2]) * scale)
                positive_rl = self.matrix_normalization(np.load(self.positive_vectors[3]) * scale)
                positive_z1 = self.matrix_normalization(np.load(self.positive_vectors[4]) * scale)
                positive_z2 = self.matrix_normalization(np.load(self.positive_vectors[5]) * scale)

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
                    model_x = torch.load(self.model_x, map_location=torch.device('cpu'))
                    model_th = torch.load(self.model_th, map_location=torch.device('cpu'))
                    model_rr = torch.load(self.model_rr, map_location=torch.device('cpu'))
                    model_rl = torch.load(self.model_rl, map_location=torch.device('cpu'))
                    model_z1 = torch.load(self.model_z1, map_location=torch.device('cpu'))
                    model_z2 = torch.load(self.model_z2, map_location=torch.device('cpu'))

                    with torch.no_grad():
                        _, hidden_x, _ = model_x(feature_x.unsqueeze(0))
                        _, hidden_th, _ = model_th(feature_th.unsqueeze(0))
                        _, hidden_rr, _ = model_rr(feature_rr.unsqueeze(0))
                        _, hidden_rl, _ = model_rl(feature_rl.unsqueeze(0))
                        _, hidden_z1, _ = model_z1(feature_z1.unsqueeze(0))
                        _, hidden_z2, _ = model_z2(feature_z2.unsqueeze(0))

                        _, positive_vec_x, _ = model_x(positive_x.unsqueeze(0))
                        _, positive_vec_th, _ = model_th(positive_th.unsqueeze(0))
                        _, positive_vec_rr, _ = model_rr(positive_rr.unsqueeze(0))
                        _, positive_vec_rl, _ = model_rl(positive_rl.unsqueeze(0))
                        _, positive_vec_z1, _ = model_z1(positive_z1.unsqueeze(0))
                        _, positive_vec_z2, _ = model_z2(positive_z2.unsqueeze(0))

                    if self.model_module == 'open':
                        prediction_x = self.obtain_score(hidden_x, positive_vec_x, distance_type='mse')
                        prediction_th = self.obtain_score(hidden_th, positive_vec_th, distance_type='mse')
                        prediction_rr = self.obtain_score(hidden_rr, positive_vec_rr, distance_type='mse')
                        prediction_rl = self.obtain_score(hidden_rl, positive_vec_rl, distance_type='mse')
                        prediction_z1 = self.obtain_score(hidden_z1, positive_vec_z1, distance_type='mse')
                        prediction_z2 = self.obtain_score(hidden_z2, positive_vec_z2, distance_type='mse')
                    else:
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
                    prediction_robot = un_status_derc[diagnostics_score]
                    runtime = df_servodata.index[-1]
                    timedelta = (runtime - df_servodata.index[0])
                    duration = "{:.2f}".format(timedelta.total_seconds() / 60)
                    create_time = datetime.now()
                    robot_threshold = self.threshold

                    self.write_postgresql(self.device_name, runtime, duration, create_time, robot_motion, robot_speed,
                                          prediction_robot, robot_threshold, formatted_prediction_axis_list,
                                          diagnostics_axis_list, self.threshold_axis)
                except Exception as e:
                    print(f"模型推理或数据库写入期间发生错误: {e}")
                    return

            else:
                print(f"Servodata文件 {event.src_path} 不存在，继续监控")

    def search_trace(self, servodata_encode):
        try:
            column_list = ['device', 'date', 'time', 'status_code', 'status_type', 'motion', 'port', 'layers',
                           'axis_r_type', 'action', 'speed', 'servodata_encode', 'empty1', 'empty2']
            df_trace = pd.read_csv(self.trace_file_path, sep=',', header=0, names=column_list, index_col=None)
            collection_data = df_trace[df_trace['servodata_encode'] == servodata_encode]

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

    def diagnostic_output(self, score, axis_name):
        if float(score) <= float(self.threshold_axis[axis_name]):
            prediction_robot = '设备正常'
        elif float(self.threshold_axis[axis_name]) < float(score) < float(self.threshold):
            prediction_robot = '设备异常'
        else:
            prediction_robot = '设备故障'

        return prediction_robot

    def write_postgresql(self, device_name, runtime, duration, creatime, robotmotion, robotspeed, predictionrobot,
                         thresholdrobot, prediction_axis_list, diagnostic_output_list, threshold_axis):
        try:
            connection = psycopg2.connect(
                dbname=self.db_params['dbname'],
                user=self.db_params['user'],
                password=self.db_params['password'],
                host=self.db_params['host'],
                port=self.db_params['port']
            )

            with connection.cursor() as cursor:
                sql = """
                INSERT INTO b17_forecast_result (DeviceName, RunTime, Prediction_Duration, CreateTime, Robot_Motion,
                Robot_Speed, Prediction_Robot, Threshold_Robot, Prediction_AxisX, Diagnostic_AxisX, Prediction_AxisRR, 
                Diagnostic_AxisRR, Prediction_AxisRL, Diagnostic_AxisRL, Prediction_AxisTH, Diagnostic_AxisTH, 
                Prediction_AxisZ1, Diagnostic_AxisZ1, Prediction_AxisZ2, Diagnostic_AxisZ2, thresholdaxisx, 
                thresholdaxisrr, thresholdaxisrl, thresholdaxisth, thresholdaxisz1, thresholdaxisz2)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """

                cursor.execute(sql, (device_name, runtime, duration, creatime, robotmotion, robotspeed,
                                     predictionrobot, thresholdrobot, prediction_axis_list[0],diagnostic_output_list[0],
                                     prediction_axis_list[1], diagnostic_output_list[1], prediction_axis_list[2],
                                     diagnostic_output_list[2], prediction_axis_list[3], diagnostic_output_list[3],
                                     prediction_axis_list[4], diagnostic_output_list[4], prediction_axis_list[5],
                                     diagnostic_output_list[5], threshold_axis['threshold_axisX'],
                                     threshold_axis['threshold_axisRR'], threshold_axis['threshold_axisRL'],
                                     threshold_axis['threshold_axisTH'], threshold_axis['threshold_axisZ1'],
                                     threshold_axis['threshold_axisZ2']))
            connection.commit()
            print("当前数据写入成功")
        except Exception as e:
            print(f"写入数据库时发生错误: {e}")
        finally:
            connection.close()

    @staticmethod
    def dataload(path):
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


class FolderMonitor:
    def __init__(self, folder_configs):
        self.folder_configs = folder_configs
        self.folder_paths = folder_configs.keys()
        self.handlers = []
        for i, folder_path in enumerate(self.folder_paths):
            configs = folder_configs.get(folder_path)
            handler = MyHandler(configs)
            self.handlers.append(handler)
        self.observers = []

    def start_monitoring(self):
        for idx, folder_path in enumerate(self.folder_paths):
            observer = Observer()
            observer.schedule(self.handlers[idx], path=folder_path, recursive=False)
            observer.start()
            self.observers.append(observer)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            for observer in self.observers:
                observer.stop()
            for observer in self.observers:
                observer.join()


if __name__ == "__main__":
    with open('config.json', 'r') as config_file:
        folder_configs = json.load(config_file)

    monitor = FolderMonitor(folder_configs)
    print('=============SIPDM start running=============')
    monitor.start_monitoring()
