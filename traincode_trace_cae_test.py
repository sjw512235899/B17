from collections import defaultdict
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from scipy.interpolate import interp1d
import os
from datetime import datetime
from models import model_CAE
from scipy.signal import medfilt
from scipy import stats
from sklearn.preprocessing import MinMaxScaler
import torch.nn as nn
import torch.optim as optim
from torch import tensor,float32,no_grad
from torch.utils.data import DataLoader, TensorDataset
from scipy.signal import butter, filtfilt
from models.model_CAE import CAE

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
    X_test = data

    # # 归一化
    X_train, X_test, scale = scale_data_separately(X_train, X_test)

    # 转换为 PyTorch 张量
    X_train_tensor = tensor(X_train, dtype=float32)
    X_test_tensor = tensor(X_test, dtype=float32)
    X_train_tensor = X_train_tensor.unsqueeze(1)
    X_test_tensor = X_test_tensor.unsqueeze(1)

    # 创建 DataLoader
    train_dataset = TensorDataset(X_train_tensor)
    test_dataset = TensorDataset(X_test_tensor)

    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True)
    test_loader = DataLoader(test_dataset, batch_size=batch_size, shuffle=False)
    return train_loader,test_loader,test_indices, scale

def train_model(device, axis, model, dataloader, criterion, optimizer, num_epochs):
    model.train()
    train_losses = []
    epoch_losses = []
    for epoch in range(num_epochs):
        running_loss = 0.0
        for data in dataloader:
            inputs = data[0]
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
    model.eval()
    test_losses = []
    with no_grad():
        for data in test_loader:
            inputs = data[0]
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
    # trq = np.diff(vel,axis = 1)
    return  trq


def calculate_threshold(diagnosis_data):
    try:
        # 计算3σ阈值
        max = np.mean(diagnosis_data)
        std_dev = np.std(diagnosis_data)
        threshold_3sigma = (1.5 * (max + 3 * std_dev), 2 * (max + 3 * std_dev))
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
    file_paths = file_paths
    # 使用进程池处理文件
    for file in file_paths :
        # 使用 pool.map() 进行并行处理
        results = process_file(file)

        # 将结果收集到 file_container 中
        file_container.append(results)

    return file_container

def main():
    axis_name = [ 'X','TH','RR','RL','Z1','Z2']
    # axis_name = [ 'RR' ]
    num_epochs = 100
    # 初始化自编码器
    batch_size = 128
    criterion_train = nn.MSELoss(reduction='mean')
    criterion_test = nn.MSELoss(reduction='none')
    base_path_testloss = fr"D:\pdm\B17\B17std_code\B17std_code\FPHT01-OVEN-RB1_result"
    axis_vel_limit = {'RR':200, 'RL':200, 'X':200, 'TH':200, 'Z1':200, 'Z2':200}
    output_txt_path = os.path.join(os.path.dirname(base_path_testloss), "Thre.csv")  # 修改输出txt的路径
    device = 'FPHT01-HPCP-RB3'
    folder_path = fr"D:\Servodata\FTP"

    # 读取并处理文件
    file_container = read_files_in_folder(folder_path)
    print('----------data_read over---------------')


    # trace_file_path = fr"D:\pdm\B17\B17std_code\B17std_code\12-oven result\trace文件\{device}_Trace.csv"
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
        if unit_container['data'] and len(unit_container['data']) > 0:
            timestamps = unit_container['time']
            x = pd.to_datetime(timestamps, errors='coerce')
            x = pd.DataFrame(x)
            x.columns = ['time']
            unit_set = np.stack(unit_container['data'], axis=0)

            trq = turn_over(unit_set)
            feature_matrix = calculate_features(trq)
            print('----------feature_calculate over---------------')

            data = pd.concat([x,pd.DataFrame(feature_matrix)], axis = 1)
            data = data.set_index('time')
            data['time'] = pd.to_datetime(data.index, errors='coerce')
            import plotly.express as px
            fig = px.line(
                data,
                title="Plot of the 28 features",
                x="time",
                y=list(range(28)),  # 绘制所有28个特征列
                template='plotly_white')
            out_dir = Path(r"D:\pdm\B17\B17std_code\B17std_code\FPHT10-HPCP-RB3\特征提取")
            out_dir.mkdir(parents=True, exist_ok=True)
            fig.write_html(out_dir / f"{device}_{axis}feature.html")
            # cf.set_config_file(offline=True)
            #确保 Time 列为日期时间格式
            # data['time'] = pd.to_datetime(data[0], errors='coerce')
            # #绘制前 18 列的数据，并将 'Time' 列作为 X 轴
            # fig = pd.DataFrame(data).iplot(
            #     title="Plot of the 28 features",
            #     xTitle="Time",
            #     yTitle="Values",
            #     kind="line",
            #     asFigure = True,
            # )
            # # 显示图表
            # fig.write_html(fr"D:\shuju\B17data\{device}_{axis}feature.html")

            cutoff_date = datetime(2025, 4, 3, 19, 0, 0)
            cutoff_date1 = datetime(2026, 8, 12, 0, 17, 0)
            timestamps = pd.to_datetime(timestamps)
            
            # 加载已有的scaler
            save_path = Path(fr"D:\pdm\B17\B17std_code\B17std_code\config\{device}\scalers")
            scale_path = save_path / f"{device}_{axis}_scale.pkl"
            if not scale_path.exists():
                print(f"Warning: Scaler file not found at {scale_path}, will create new one.")
                train_loader, test_loader, test_indices, scale = train_test_spilit(feature_matrix, timestamps, cutoff_date, cutoff_date1, batch_size)
                save_path.mkdir(parents=True, exist_ok=True)
                joblib.dump(scale, scale_path)
            else:
                print(f"Loading scaler from {scale_path}")
                scale = joblib.load(scale_path)
                # 使用加载的scaler对数据进行归一化
                if len(feature_matrix.shape) == 2:
                    num_samples, num_points = feature_matrix.shape
                    normalized_data = scale.transform(feature_matrix)
                else:
                    num_samples, num_points, num_features = feature_matrix.shape
                    data_reshaped = feature_matrix.reshape(-1, num_features)
                    data_scaled_reshaped = scale.transform(data_reshaped)
                    normalized_data = data_scaled_reshaped.reshape(num_samples, num_points, num_features)
                
                # 转换为 PyTorch 张量
                X_test_tensor = tensor(normalized_data, dtype=float32)
                X_test_tensor = X_test_tensor.unsqueeze(1)
                # 创建 DataLoader
                test_dataset = TensorDataset(X_test_tensor)
                test_loader = DataLoader(test_dataset, batch_size=batch_size, shuffle=False)
                test_indices = (cutoff_date1 < timestamps)

            # 加载已有的模型（屏蔽训练环节）
            model_save_path = Path(fr"D:\pdm\B17\B17std_code\B17std_code\config\{device}\models")
            model_path = model_save_path / f"{device}_{axis}_CAEmodel.pkl"
            if not model_path.exists():
                raise FileNotFoundError(f"Model file not found at {model_path}. Please train the model first or check the path.")
            print(f"Loading model from {model_path}")
            trained_model = joblib.load(model_path)
            
            # 测试模型
            test_losses, inputs, outputs = test_model(trained_model, test_loader, criterion_test)
            print(f'-------{device}__{axis} is over-----------')
            # 1. 构造 DataFrame
            df = pd.DataFrame({
                'Time': timestamps,
                'Test Losses': test_losses
            })

            #  绘图
            import plotly.express as px
            fig = px.line(
                df,
                x='Time',
                y='Test Losses',
                title='Plot of the mse',
                labels={'Time': 'Time', 'Test Losses': 'Values'},
                template='plotly_white'
            )
            # 3. 微调字体（可选）
            fig.update_layout(
                title_font={'size': 14, 'family': 'Arial', 'color': 'black'},
                xaxis_title_font={'size': 12, 'family': 'Arial', 'color': 'black'},
                yaxis_title_font={'size': 12, 'family': 'Arial', 'color': 'black'}
            )
            # 4. 保存
            out_dir = Path(fr"D:\pdm\B17\B17std_code\B17std_code\FPHT10-HPCP-RB3\config\{device}\loss")
            out_dir.mkdir(parents=True, exist_ok=True)
            fig.write_html(out_dir / f"{device}_{axis}.html")


if __name__ == "__main__":
    main()