import multiprocessing
import pickle
from collections import defaultdict
from multiprocessing import Pool, cpu_count
import joblib
import numpy as np
import pandas as pd
from scipy.interpolate import interp1d
import os
from datetime import datetime
from scipy.signal import medfilt
from scipy import stats
from models.model_CAE import CAE
import torch
from sklearn.preprocessing import MinMaxScaler
import matplotlib.pyplot as plt
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, TensorDataset, Subset
import matplotlib.dates as mdates
import cufflinks as cf
import concurrent.futures
from models.SIPDM_V9 import SIPDM
from scipy.signal import butter, filtfilt

def actUnitSplitFunc(signal_vel_datas, window_size, vel_limit):
    vel_smo = abs(medfilt(signal_vel_datas, kernel_size=window_size))
    vel_len = len(vel_smo)
    cal_label = False
    act_idx = [-1, -1]
    act_idx_list, max_vel_list = [], []

    for idx in range(0, vel_len - 4):
        vel0, vel1, vel2, vel3, vel4 = vel_smo[idx], vel_smo[idx + 1], vel_smo[idx + 2], vel_smo[idx + 3], vel_smo[
            idx + 4]
        if (~cal_label) and (
                (vel0 <= 2) and (vel0 <= vel1) and (vel1 <= vel2) and (vel2 <= vel3) and (vel3 <= vel4) and (
                vel4 > vel0)):
            cal_label = True
            act_idx[0] = idx
        if (cal_label) and (
                (vel4 <= 50) and (vel4 <= vel3) and (vel3 <= vel2) and (vel2 <= vel1) and (vel1 <= vel0) and (
                vel0 > vel4)):
            cal_label = False
            end_idx = min(idx + 50, len(vel_smo))  # 确保不会超出数据长度
            subarray = vel_smo[idx:end_idx]
            # 找到子数组中的最小值的索引
            min_idx_in_subarray = np.argmin(subarray)
            act_idx[-1] = idx + min_idx_in_subarray
        if ((act_idx[0] != -1) & (act_idx[-1] != -1)):
            act_unit_vel = vel_smo[act_idx[0]:(act_idx[-1] + 1)]
            act_vel_max = max(act_unit_vel)
            if act_vel_max > vel_limit:
                act_idx_list.append(act_idx)
            act_idx = [-1, -1]

    if len(act_idx_list) == 0:
        unit_label = 0
        act_unit_idx = []
    else:
        unit_label = 1
        act_unit_idx = act_idx_list

    return unit_label, act_unit_idx

def train_test_spilit(data, timestamps, cutoff_date,cutoff_date1, batch_size):
    # 切分数据为训练集和测试集
    # train_indices = (cutoff_date < timestamps) & (cutoff_date1 > timestamps)
    # test_indices =   (cutoff_date > timestamps)
    train_indices = (cutoff_date1 > timestamps)
    test_indices = (cutoff_date1 < timestamps)
    X_train = data[train_indices]
    X_test = data[test_indices]

    # # 归一化
    X_train, X_test, scale = scale_data_separately(X_train, X_test)

    # 转换为 PyTorch 张量
    X_train_tensor = torch.tensor(X_train, dtype=torch.float32)
    X_test_tensor = torch.tensor(X_test, dtype=torch.float32)
    X_train_tensor = X_train_tensor.unsqueeze(1)
    X_test_tensor = X_test_tensor.unsqueeze(1)

    # 创建 DataLoader
    train_dataset = TensorDataset(X_train_tensor)
    test_dataset = TensorDataset(X_test_tensor)

    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True)
    test_loader = DataLoader(test_dataset, batch_size=batch_size, shuffle=False)
    return train_loader,test_loader,test_indices, scale

def train_model(device, axis, model, dataloader, criterion, optimizer, num_epochs):
    DEVICE = torch.device('cuda')
    model.to(DEVICE)
    model.train()
    train_losses = []
    epoch_losses = []
    for epoch in range(num_epochs):
        running_loss = 0.0
        for data in dataloader:
            inputs = data[0].to(DEVICE)
            optimizer.zero_grad()
            outputs = model(inputs)
            loss = criterion(outputs, inputs)
            loss.backward()
            optimizer.step()
            running_loss += loss.item() * inputs.size(0)
        epoch_loss = running_loss / len(dataloader.dataset)
        epoch_losses.append(epoch_loss)
        print(f'{device}_{axis} Training AE , Epoch [{epoch + 1}/{num_epochs}], Loss: {np.mean(epoch_losses):.4f}')
    return train_losses,model

def test_model(model, test_loader, criterion):
    DEVICE = torch.device('cuda')
    model.to(DEVICE)
    model.eval()
    test_losses = []
    with torch.no_grad():
        for data in test_loader:
            inputs = data[0].to(DEVICE)
            outputs = model(inputs)
            loss = criterion(outputs, inputs).mean(dim=(1,2))
            test_losses.extend(loss.cpu().numpy())
    return test_losses, inputs.cpu().numpy(), outputs.cpu().numpy()

def scale_data_separately(data_train, data_test):
    if len(data_train.shape) ==  3:
        num_samples, num_points, num_features = data_train.shape
        data_reshaped = data_train.reshape(-1, num_features)
        scaler = MinMaxScaler()
        data_scaled_reshaped = scaler.fit_transform(data_reshaped)
        x_train = data_scaled_reshaped.reshape(num_samples, num_points, num_features)


        num_samples, num_points, num_features = data_test.shape
        data_reshaped = data_test.reshape(-1, num_features)
        data_scaled_reshaped = scaler.transform(data_reshaped)
        x_test = data_scaled_reshaped.reshape(num_samples, num_points, num_features)

    if len(data_train.shape) ==  2:
        num_samples, num_points = data_train.shape
        data_reshaped = data_train
        scaler = MinMaxScaler()
        data_scaled_reshaped = scaler.fit_transform(data_reshaped)
        x_train = data_scaled_reshaped

        num_samples, num_points = data_test.shape
        flattened_data = data_test
        normalized_data = scaler.transform(flattened_data)
        x_test = normalized_data
    return x_train, x_test, scaler



def highpass_filter(data, cutoff_frequency, sampling_rate, order=4):
    # 计算 Nyquist 频率
    nyquist = 0.5 * sampling_rate
    # 归一化截止频率
    normal_cutoff = cutoff_frequency / nyquist
    # 设计 Butterworth 高通滤波器
    b, a = butter(order, normal_cutoff, btype='high', analog=False)
    # 应用滤波器
    filtered_data = filtfilt(b, a, data)
    return filtered_data

def calculate_features(dataframe):
    feature_matrix = []
    for i in range(dataframe.shape[0]):
        raw_unit_trq = dataframe[i,:]
        sampling_frequency = 125
        features = []
        data = raw_unit_trq
        # 应用高通滤波器，设置截止频率为 10 Hz
        # cutoff_frequency = 2  # 截止频率 10 Hz
        # data = highpass_filter(signal, cutoff_frequency, sampling_frequency)
        max_value = np.max(data)  # 最大值
        min_value = np.min(data)  # 最小值
        p_p_value = max_value - min_value  # 峰峰值
        mean = np.mean(data)  # 均值
        square_root_amplitude = (np.sum(np.sqrt(abs(data))) / len(data)) ** 2  # 方根幅值
        std = np.std(data)  # 标准差
        kurtosis = stats.kurtosis(data)  # 峭度
        skewness = stats.skew(data)  # 偏度
        features = [max_value, min_value,p_p_value, mean, square_root_amplitude,
                    std, kurtosis, skewness]

        data = data - mean
        data_fft = np.fft.fft(data)
        for i in range(5):
            mag = np.abs(data_fft)[6 + (i * 50): 6 + ((i + 1) * 50)]  # 信号幅值
            freq = np.fft.fftfreq(len(data), 1 / sampling_frequency)[6 + (i * 50): 6 + ((i + 1) * 50)]
            ps = mag ** 2 / 50  # 功率谱
            fc = np.sum(freq * ps) / np.sum(ps)  # 重心频率
            mf = np.mean(ps)  # 平均频率
            ef = np.sum(mag ** 2)  # 能量
            freq_tile = np.tile(freq.reshape(1, -1), (1, 1))  # 复制 m 行
            fc_tile = np.tile(fc.reshape(-1, 1), (1, freq_tile.shape[1]))
            vf = np.sum(np.square(freq_tile - fc_tile) * ps) / np.sum(ps)  # 频率方差
            features.extend([fc, mf, ef, vf])
        feature_matrix.append(features)
    feature_matrix_np = np.stack(feature_matrix, axis=0)
    return feature_matrix_np

def interpFunc(device_datas):
    feature_container = []
    Time = []
    for i in range(len(device_datas)):
        time = device_datas[i].iloc[0,0]
        raw_unit_vel = device_datas[i].iloc[:,1].values
        raw_unit_trq = device_datas[i].iloc[:,2].values
        original_len = len(raw_unit_vel)
        new_index = np.linspace(0, original_len - 1, num=512)
        vel_interpolator = interp1d(np.arange(original_len), raw_unit_vel, kind='linear', fill_value="extrapolate")
        interpolated_vel = vel_interpolator(new_index)
        trq_interpolator = interp1d(np.arange(original_len), raw_unit_trq, kind='linear', fill_value="extrapolate")
        interpolated_trq = trq_interpolator(new_index)
        interpolated_datas  = pd.DataFrame({
            'vel': interpolated_vel,
            'trq': interpolated_trq
        })
        feature_container.append(interpolated_datas)
        Time.append(time)
    x = np.stack(feature_container, axis=0)
    return  x,Time


def dataload(path, mode):
    if path.endswith('.txt'):
        try:
            columns_list = ['time', 'rr_pd', 'rr_s', 'rl_pd', 'rl_s', 'z1_pd', 'z1_s', 'th_pd', 'th_s', 'x_pd',
                            'x_s', 'z2_pd', 'z2_s', 'rr_t', 'rl_t', 'z1_t', 'th_t', 'x_t', 'z2_t']
            if mode == 6:
                usecols = [0, 2, 3, 5, 6, 8, 9, 11, 12, 14, 15, 17, 18, 25, 27, 29, 31, 33, 35]
            else:
                usecols = [0, 2, 3, 5, 6, 8, 9, 11, 12, 17, 18, 14, 15, 25, 27, 29, 31, 35, 33]
            df_servodata = pd.read_csv(path, header=None, names=columns_list, usecols=usecols, parse_dates=['time'])
            return df_servodata
        except Exception as e:
            print(f"Error during data loading: {e}. Skipping file: {path}")
            return None

def datacovert(data):
    columns_list = ['Time', 'PositionError_RR', 'Speed_RR', 'PositionError_RL', 'Speed_RL',
                    'PositionError_Z1', 'Speed_Z1', 'PositionError_TH', 'Speed_TH',
                    'PositionError_X', 'Speed_X', 'PositionError_Z2', 'Speed_Z2',
                    'Torque_RR', 'Torque_RL', 'Torque_Z1', 'Torque_TH', 'Torque_X', 'Torque_Z2']
    # 数据库数据的列名
    # selected_df = data[
    #     ['TIME', 'RR_PD', 'RR_S', 'RL_PD', 'RL_S', 'Z1_PD', 'Z1_S', 'TH_PD', 'TH_S', 'X_PD', 'X_S', 'Z2_PD',
    #      'Z2_S', 'RR_T', 'RL_T', 'Z1_T', 'TH_T', 'X_T', 'Z2_T']].copy()
    selected_df = data[
    	['time', 'rr_pd', 'rr_s', 'rl_pd', 'rl_s', 'z1_pd', 'z1_s', 'th_pd', 'th_s', 'x_pd', 'x_s', 'z2_pd',
    	 'z2_s', 'rr_t', 'rl_t', 'z1_t', 'th_t', 'x_t', 'z2_t']].copy()

    selected_df.columns = columns_list
    numeric_columns = [col for col in selected_df.columns if col != 'time']
    selected_df[numeric_columns] = selected_df[numeric_columns].apply(pd.to_numeric, errors='coerce')
    # selected_df.set_index('Time', inplace=True)
    return selected_df


def UnitSplit( df, time,arg_speed, arg_torgue, vel_limit):
    data_container = []
    signal_vel_datas = df[arg_speed].tolist()
    unit_label, act_unit_idx = actUnitSplitFunc(signal_vel_datas, 15, vel_limit)
    axis_data = pd.concat([df[time], df[arg_speed], df[arg_torgue]], axis=1)
    if unit_label == 1:
        for i in range(len(act_unit_idx)):
            active_unit_data = axis_data.iloc[act_unit_idx[i][0]:act_unit_idx[i][1] + 1]
            data_container.append(active_unit_data)
    else:
        data_container = 0
    return data_container


def search_trace(servodata_encode, df_trace):
    try:
        collection_data = df_trace[df_trace['servodata_encode'] == servodata_encode]
        if len(collection_data) != 0:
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

def turn_over(unit_set):
    vel = unit_set[:, :, 0]
    trq = unit_set[:, :, 1]
    mean = np.mean(trq[:, 0])
    min_values = np.min(vel, axis=1)
    valid_columns = np.where((min_values < -10))[0]
    # trq[valid_columns, :] = (2 * mean) - trq[valid_columns, :]
    return  trq


def calculate_threshold(diagnosis_data):
    try:
        # 计算3σ阈值
        max = np.mean(diagnosis_data)
        std_dev = np.std(diagnosis_data)
        threshold_3sigma = (2 * (max + 3 * std_dev), 3 * (max + 3 * std_dev))
        return threshold_3sigma

    except Exception as e:
        print(f"阈值计算出现错误: {e}")
        return None, None, None


def process_file(file_path):
    """
    处理单个文件：加载并转换数据
    """
    print(f'{file_path}')
    origindata = dataload(file_path, mode = 6)
    data = datacovert(origindata)
    return {'data': data}


def read_files_in_folder(folder_path):
    """
    并行处理文件夹中的所有文件
    """
    file_container = []

    # 获取所有 txt 文件路径
    file_paths = [os.path.join(folder_path, filename) for filename in os.listdir(folder_path) if
                  filename.endswith('.txt')]
    file_paths = file_paths[-15000:]
    # 使用进程池处理文件
    with multiprocessing.Pool(processes=multiprocessing.cpu_count()) as pool:
        # 使用 pool.map() 进行并行处理
        results = pool.map(process_file, file_paths)

        # 将结果收集到 file_container 中
        file_container.extend(results)

    return file_container

def main():
    # axis_name = ['X','TH','RR','RL','Z1','Z2']
    axis_name = ['RR']
    num_epochs = 100
    # 初始化自编码器
    batch_size = 256
    criterion_train = nn.MSELoss(reduction='mean')
    criterion_test = nn.MSELoss(reduction='none')
    base_path_testloss = fr"D:\shuju\B17data\results\V9"
    axis_vel_limit = {'RR':200, 'RL':200, 'X':200, 'TH':200, 'Z1':200, 'Z2':200}
    output_txt_path = os.path.join(os.path.dirname(base_path_testloss), "Thre.csv")  # 修改输出txt的路径
    device = 'FPHT05-UNLD-RB1'
    folder_path = fr"D:\shuju\B17data\test"

    # 读取并处理文件
    file_container = read_files_in_folder(folder_path)
    print('----------data_read over---------------')


    # trace_file_path = fr"D:\shuju\B17data\Trace文件\{device}_Trace.csv"
    column_list = ['device', 'date', 'time', 'status_code', 'status_type', 'motion', 'port', 'layers',
                   'axis_r_type', 'action', 'speed', 'servodata_encode', 'empty1', 'empty2']
    # df_trace = pd.read_csv(trace_file_path, sep=',', header=0, names=column_list, index_col=None,
    #                        low_memory=False)

    #分轴处理
    feature_container = []
    combined_data = [entry['data'] for entry in file_container]
    # robot_speed = [entry['robot_speed'] for entry in file_container]

    for axis in axis_name:
        unit_container = defaultdict(list)
        for txtdata in combined_data:
            # robot_speed_txtdata = 100/speed
            # numeric_columns = txtdata.select_dtypes(include=['number'])
            # txtdata[numeric_columns.columns] = numeric_columns * float(robot_speed_txtdata)
            df_axis = UnitSplit(txtdata, 'Time',f'Speed_{axis}', f'Torque_{axis}',axis_vel_limit[axis])
            if df_axis:
                intep_data,time = interpFunc(df_axis)
                unit_container['data'].extend(intep_data)
                unit_container['time'].extend(time)
        # with open(fr"D:\shuju\B17data\FPHT12-OVEN-RB1_{axis}.pkl", 'wb') as f:
        #     pickle.dump(unit_container, f)
        # with open(fr"D:\shuju\B17data\{device}_{axis}.pkl", 'rb') as f:
        #     unit_container = pickle.load(f)
        if unit_container['data'] is not None:
            timestamps = unit_container['time']
            x = pd.to_datetime(timestamps, errors='coerce')
            x = pd.DataFrame(x)
            x.columns = ['time']
            unit_set = np.stack(unit_container['data'], axis=0)

            trq = turn_over(unit_set)
            feature_matrix = calculate_features(trq)
            print('----------feature_calculate over---------------')
            # data = pd.concat([x,pd.DataFrame(feature_matrix)], axis = 1)
            # data = data.set_index('time')
            # cf.set_config_file(offline=True)
            # #确保 Time 列为日期时间格式
            # data['Time'] = pd.to_datetime(data[0], errors='coerce')
            # #绘制前 18 列的数据，并将 'Time' 列作为 X 轴
            # fig = pd.DataFrame(feature_matrix).iplot(
            #     title="Plot of the 28 features",
            #     xTitle="Time",
            #     yTitle="Values",
            #     kind="line",
            #     asFigure = True,
            # )
            # # 显示图表
            # fig.write_html(fr"D:\shuju\B17data\{device}_{axis}feature.html")
            cutoff_date = datetime(2024, 6, 10)
            cutoff_date1 = datetime(2024, 12, 4,2,6,0)
            timestamps = pd.to_datetime(timestamps)
            train_loader,test_loader,test_indices,scale = train_test_spilit(feature_matrix, timestamps, cutoff_date,cutoff_date1, batch_size)
            joblib.dump(scale, fr"D:\shuju\B17data\results\V9\config\{device}_{axis}_scale.pkl")
            # 训练 CAE
            model = CAE()
            optimizer = optim.Adam(model.parameters(), lr=0.001)
            train_losses,trained_model = train_model(device, axis, model, train_loader, criterion_train, optimizer, num_epochs)

            # 冻结编码器中的卷积层
            for module in trained_model.encoder:
                if isinstance(module, nn.Conv1d):
                    for param in module.parameters():
                        param.requires_grad = False

            # for module in trained_model.encoder:
            #     if isinstance(module, nn.Linear):
            #         for param in module.parameters():
            #             param.requires_grad = False


            total_size = len(test_loader.dataset)
            one_tenth_size = total_size // 2
            start_index = total_size - one_tenth_size
            end_index = total_size

            # 获取后一部分 1/10 的索引
            one_tenth_indices = list(range(1,start_index))

            # 生成一个新的 DataLoader，包含后一部分的 1/10 数据
            one_tenth_test_dataset = Subset(test_loader.dataset, one_tenth_indices)
            one_tenth_test_loader = DataLoader(one_tenth_test_dataset, batch_size=32, shuffle=False)

            train_losses, trained_model = train_model(device, axis, trained_model, one_tenth_test_loader, criterion_train, optim.Adam(trained_model.parameters(), lr=0.0001),
                                                      50)
            joblib.dump(trained_model, fr"D:\shuju\B17data\results\V9\config\{device}_{axis}_CAEmodel.pkl")
            test_losses, inputs, outputs = test_model(trained_model, test_loader, criterion_test)
            print(f'-------{device}__{axis} is over-----------')

            #绘图testloss
            threshold= calculate_threshold(test_losses[:500])

            # 确保您已启用离线模式
            cf.set_config_file(offline=True)

            # 创建图表
            fig = pd.DataFrame(test_losses).iplot(
                title="Plot of the mse",
                xTitle="Time",
                yTitle="Values",
                kind="line",
                asFigure=True
            )
            fig.add_hline(y=threshold[0], line=dict(color='blue', dash='dash', width=2))
            fig.add_hline(y=threshold[1], line=dict(color='red', dash='dash', width=2))
            # fig.show()
            fig.write_html(fr"D:\shuju\B17data\results\V9\{device}_{axis}.html")

            with open(output_txt_path, 'a') as file:  # 使用修改后的输出txt路径
                file.write(f"{device},{axis},{threshold}\n")
                print("计算完成")

if __name__ == "__main__":
    main()