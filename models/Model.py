import torch
import numpy as np
import scipy
import glob
import pandas as pd



class Models():
    def __init__(self,df,positive_sample_feature_path,threshold):
        # df.set_index("eventtime", inplace=True)
        self.df = df[['speed', 'torque', 'position']].astype(float)

        # self.df = df
        self.positive_sample_feature_path = positive_sample_feature_path
        self.threshold = threshold


    def matrix_normalization(self,feature_matrix):
        feature_matrix_tensor = torch.tensor(feature_matrix, dtype=torch.float32)
        # 计算每列的最大值的位数
        max_digits = torch.ceil(torch.log10(torch.abs(feature_matrix_tensor).max(dim=0).values.abs()))
        # 构建位数矩阵
        digits_matrix = 10 ** max_digits
        # 对数据进行归一化
        normalized_feature_matrix = (feature_matrix_tensor.clone().detach() / digits_matrix).unsqueeze(1)
        return normalized_feature_matrix

    def calculate_features(self,dataframe, feature_axis):
        feature_matrix = []
        for feature_name in feature_axis:
            signal = dataframe[feature_name].values
            max_value = np.max(signal)  # 最大值
            min_value = np.min(signal)  # 最小值
            peak_to_peak = np.ptp(signal)  # 最大值与最小值的插值
            rms = np.sqrt(np.mean(np.square(signal)))  # 均方根
            abs_mean = np.mean(np.abs(signal))  # 绝对值平均值
            kurtosis = scipy.stats.kurtosis(signal)  # 峰度
            skewness = scipy.stats.skew(signal)  # 偏度
            freq_result = np.fft.fft(signal)  # 傅里叶变换
            freqs = np.fft.fftfreq(len(signal), 1 / 125)
            freq_amp_mean = np.mean(np.abs(freq_result))
            kurtosis_freq = scipy.stats.kurtosis(np.abs(freq_result))
            max_power_freq = freqs[np.argmax(np.abs(freq_result))]
            feature_axis_list = [max_value, min_value, peak_to_peak, rms, abs_mean, kurtosis,
                                 skewness, freq_amp_mean, kurtosis_freq, max_power_freq]

            feature_matrix.append(feature_axis_list)
        feature_matrix_np = np.array(feature_matrix, dtype='float32')
        return feature_matrix_np


    def obtain_score(self,feature_vector, positive_vector, distance_type='mse'):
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
            # Cosine similarity ranges from -1 to 1, so convert to distance
            return 1 - similarity
        else:
            raise ValueError("无效的距离类型!支持的类型: 'euclidean', 'manhattan', 'mse', 'cosine'")

    def feature_results(self,real_time_data_feature):
        feature_result = {}
        #速度特征值
        feature_result['speed_max'] = float(real_time_data_feature[0][0])
        feature_result['speed_rms'] = float(real_time_data_feature[0][3])
        feature_result['speed_kur'] = float(real_time_data_feature[0][5])

        feature_result['torque_max'] = float(real_time_data_feature[1][0])
        feature_result['torque_rms'] = float(real_time_data_feature[1][3])
        feature_result['torque_kur'] = float(real_time_data_feature[1][5])

        feature_result['position_max'] = float(real_time_data_feature[2][0])
        feature_result['position_rms'] = float(real_time_data_feature[2][3])
        feature_result['position_kur'] = float(real_time_data_feature[2][5])

        
        return feature_result

    def main(self):

        #正样本特征数据归一化
        positive_feature = self.matrix_normalization(np.load(self.positive_sample_feature_path))
        # print(positive_feature)
        #实时数据
        real_time_data = (self.df, ['speed', 'torque', 'position'])
        # 实时数据特征提取
        real_time_data_feature = self.calculate_features(*real_time_data)

        feature_result = self.feature_results(real_time_data_feature)

        # 实时数据特征归一化
        real_time_feature = self.matrix_normalization(real_time_data_feature)
        # print(real_time_feature)
        if np.isnan(real_time_feature).any():
            # 使用 np.nan_to_num() 函数将 NaN 替换为 0
            real_time_feature = torch.tensor(np.nan_to_num(real_time_feature, nan=0))
        # print(real_time_feature)
        prediction = self.obtain_score(real_time_feature, positive_feature, distance_type='mse')
        # print(prediction)
        if prediction < self.threshold:
            prediction_robot = '设备正常'
        # elif self.threshold[0] < prediction < self.threshold[1]:
        #     prediction_robot = '设备异常'
        else:
            prediction_robot = '设备故障'

        return prediction_robot,float(prediction),feature_result


# def dfConvert(df, cols):
#     df = df[['eventtime', 'speed', 'torque', 'position']]
#     df.set_index('eventtime', inplace=True)
#     df = df[['speed', 'torque', 'position']].astype(float)
#     df = df[(df['speed'] > float(25)) | (df['speed'] < float(-25))].dropna()
#     return df
#
# if __name__ == '__main__':
#     csv_path = r'../../DATA/RSB011222/20240603/csv'
#     csv_path_list = glob.glob(csv_path + '/*.csv')
#     positive_sample_feature_path = '.././feature/RSB30R1/rsb30r1_positive_features.npy'
#     threshold=0.5
#     for csv in csv_path_list:
#         df = pd.read_csv(csv)
#         data_frame = dfConvert(df, ['speed', 'torque', 'position'])
#         model,pred,feature_result = Models(data_frame,positive_sample_feature_path,threshold).main()
#         # print(model,pred)






