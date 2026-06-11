import numpy as np
import scipy.stats
import pandas as pd
import pywt
'''
def calculate_features(dataframe, state_Parameter):
    """
    对指定的 DataFrame 和参数计算特征集
    :param dataframe: 输入的 DataFrame，包含信号数据
    :param state_Parameter: 需要计算特征的状态参数，如速度、扭矩、位置偏差...
    :return: 一个合并后的特征集， DataFrame形式，每行是一个参数（如位置偏差...）的特征
    """

    feature_df_sum=pd.DataFrame()

    # 遍历每个参数列
    for feature_name in state_Parameter:
        signal = dataframe[feature_name].values

        # 计算特征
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

        # 组装特征为字典
        feature_values = {
            "Max": max_value,
            "Min": min_value,
            "PTP": peak_to_peak,
            "RMS": rms,
            "AbsMean": abs_mean,
            "Kurtosis": kurtosis,
            "Skewness": skewness,
            "FreqAmpMean": freq_amp_mean,
            "FreqKurtosis": kurtosis_freq,
            "PeakFreq": max_power_freq,
        }

        # 将特征保存为 DataFrame
        feature_df = pd.DataFrame([feature_values], index=[feature_name])
        feature_df_sum = pd.concat([feature_df_sum, feature_df])

    return feature_df_sum
'''

from scipy.signal import butter, filtfilt

def highpass_butterworth(signal, fs, cutoff, order=4):
    """
    使用巴特沃斯高通滤波器去趋势
    :param signal: 输入信号
    :param cutoff: 截止频率（Hz）
    :param fs: 采样频率（Hz）
    :param order: 滤波器阶数
    :return: 去趋势后的信号
    """
    nyquist = 0.5 * fs  # 奈奎斯特频率
    normal_cutoff = cutoff / nyquist  # 归一化截止频率
    b, a = butter(order, normal_cutoff, btype='high', analog=False)  # 高通滤波器系数
    filtered_signal = filtfilt(b, a, signal)  # 双向滤波
    return filtered_signal

class FeatureExtractor:
    def __init__(self, dataframe, sampling_rate=125):
        """
        初始化特征提取类
        :param dataframe: 输入的 DataFrame，包含信号数据
        :param sampling_rate: 信号的采样频率（Hz）
        """
        self.dataframe = dataframe
        self.sampling_rate = sampling_rate

    def calculate_time_frequency_features(self, state_Parameter):
        """
        计算时域和频域特征
        :param state_Parameter: 需要计算特征的状态参数（如速度、扭矩、位置偏差...）
        :return: 一个合并后的特征集，DataFrame形式
        """
        feature_df_sum = pd.DataFrame()

        # 遍历每个参数列
        for feature_name in state_Parameter:
            signal = self.dataframe[feature_name].values

            # 计算时域和频域特征
            max_value = np.max(signal)
            min_value = np.min(signal)
            peak_to_peak = np.ptp(signal)
            rms = np.sqrt(np.mean(np.square(signal)))
            abs_mean = np.mean(np.abs(signal))
            kurtosis = scipy.stats.kurtosis(signal)
            skewness = scipy.stats.skew(signal)
            freq_result = np.fft.fft(signal)
            freqs = np.fft.fftfreq(len(signal), 1 / self.sampling_rate)
            freq_amp_mean = np.mean(np.abs(freq_result))
            kurtosis_freq = scipy.stats.kurtosis(np.abs(freq_result))
            max_power_freq = freqs[np.argmax(np.abs(freq_result))]

            # 组装特征为字典
            feature_values = {
                "Max": max_value,
                "Min": min_value,
                "PTP": peak_to_peak,
                "RMS": rms,
                "AbsMean": abs_mean,
                "Kurtosis": kurtosis,
                "Skewness": skewness,
                "FreqAmpMean": freq_amp_mean,
                "FreqKurtosis": kurtosis_freq,
                "PeakFreq": max_power_freq,
            }

            # 将特征保存为 DataFrame
            feature_df = pd.DataFrame([feature_values], index=[feature_name])
            feature_df_sum = pd.concat([feature_df_sum, feature_df])

        return feature_df_sum

    def calculate_wavelet_packet_features(self, state_Parameter, wavelet='db4', maxlevel=3):
        """
        计算小波包分解的频带能量特征
        :param state_Parameter: 需要计算特征的状态参数（如速度、扭矩等）
        :param wavelet: 小波包分解所用的小波基函数（默认 'db4'）
        :param maxlevel: 小波包分解的层数（默认 3 层）
        :return: 一个合并后的特征集，DataFrame形式
        """
        feature_df_sum = pd.DataFrame()

        # 遍历每个参数列
        for feature_name in state_Parameter:
            signal = self.dataframe[feature_name].values
            signal = highpass_butterworth(signal, cutoff=1, fs=125)
            # 小波包分解
            wp = pywt.WaveletPacket(data=signal, wavelet=wavelet, mode='symmetric', maxlevel=maxlevel)
            nodes = wp.get_level(maxlevel, order='freq')  # 第 maxlevel 层的所有频带
            total_energy = 0
            energy_ratios = {}

            # 计算每个频带的能量
            for i, node in enumerate(nodes):
                coeffs = node.data
                energy = np.sum(coeffs ** 2)  # 计算当前频带的能量
                total_energy += energy
                energy_ratios[f'E_{i}'] = energy

            # 归一化能量占比
            for band, energy in energy_ratios.items():
                # energy_ratios[band] = energy / total_energy if total_energy != 0 else 0
                energy_ratios[band] = np.sqrt(energy / total_energy) if total_energy != 0 else 0
            # 将频带能量占比添加为特征
            feature_df = pd.DataFrame([energy_ratios], index=[feature_name])
            feature_df_sum = pd.concat([feature_df_sum, feature_df])

        return feature_df_sum

    def calculate_entropy_features(self, state_Parameter, m=2, r=0.2, scales=5):
        """
        计算熵特征（信息熵、样本熵、多尺度熵）
        :param state_Parameter: 需要计算特征的状态参数（如速度、扭矩、位置偏差...）
        :param m: 样本熵和多尺度熵的模式长度
        :param r: 样本熵和多尺度熵的相似性阈值
        :param scales: 多尺度熵的尺度范围
        :return: 一个合并后的特征集，DataFrame形式
        """

        def sample_entropy(signal, m, r):
            """
            样本熵（Sample Entropy）的计算
            :param signal: 输入信号
            :param m: 模式长度
            :param r: 相似性阈值（相对信号标准差）
            :return: 样本熵值
            """
            n = len(signal)
            r *= np.std(signal)

            def _phi(m):
                x = np.array([signal[i:i + m] for i in range(n - m + 1)])
                count = np.sum(np.sum(np.abs(x[:, None] - x[None, :]), axis=2) <= r, axis=0)
                return np.sum(count - 1) / (n - m + 1)

            return -np.log(_phi(m + 1) / _phi(m))

        def multiscale_entropy(signal, m, r, scales):
            """
            多尺度熵（Multiscale Entropy）的计算
            :param signal: 输入信号
            :param m: 模式长度
            :param r: 相似性阈值（相对信号标准差）
            :param scales: 多尺度熵的尺度范围
            :return: 多尺度熵值列表
            signal[:len(signal) // scale * scale]是为了确保信号长度是scale的整数倍，防止reshape报错
            """
            ms_entropy = []
            for scale in range(1, scales + 1):
                coarse_signal = np.mean(signal[:len(signal) // scale * scale].reshape(-1, scale), axis=1)
                ms_entropy.append(sample_entropy(coarse_signal, m, r))
            return ms_entropy
        feature_df_sum = pd.DataFrame()

        # 遍历每个参数列
        for feature_name in state_Parameter:
            signal = self.dataframe[feature_name].values

            # 信息熵计算
            hist, _ = np.histogram(signal, bins=50, density=True)
            prob = hist / np.sum(hist)
            information_entropy = -np.sum(prob * np.log(prob + 1e-12))  # 避免 log(0)

            # 样本熵计算
            sample_entropy_value = sample_entropy(signal=signal, m=m, r=r)

            # 多尺度熵计算
            multiscale_entropy_values = multiscale_entropy(signal, m, r, scales)
            multiscale_entropy_dict = {f"MS_Entropy_Scale_{i + 1}": mse for i, mse in enumerate(multiscale_entropy_values)}

            # 组装特征为字典
            feature_values = {
                "InformationEntropy": information_entropy,
                "SampleEntropy": sample_entropy_value,
                **multiscale_entropy_dict,  # 添加多尺度熵
            }

            # 将特征保存为 DataFrame
            feature_df = pd.DataFrame([feature_values], index=[feature_name])
            feature_df_sum = pd.concat([feature_df_sum, feature_df])

        return feature_df_sum

    def calculate_dimensionless_features(self, state_Parameter):
        """
        计算无量纲参数特征
        :param state_Parameter: 需要计算特征的状态参数（如速度、扭矩、位置偏差...）
        :return: 一个合并后的无量纲特征集，DataFrame形式
        """
        feature_df_sum = pd.DataFrame()

        # 遍历每个参数列
        for feature_name in state_Parameter:
            signal = self.dataframe[feature_name].values

            # 计算无量纲特征
            max_value = np.max(signal)
            abs_mean = np.mean(np.abs(signal))
            rms = np.sqrt(np.mean(np.square(signal)))
            mean_square = np.mean(signal ** 2)
            mean_sqrt_abs = np.mean(np.sqrt(np.abs(signal)))
            fourth_moment = np.mean(signal ** 4)
            variance = np.var(signal)

            # 计算无量纲参数
            crest_factor = max_value / rms if rms != 0 else 0
            kurtosis_indicator = fourth_moment / (mean_square ** 2) if mean_square != 0 else 0
            impulse_factor = max_value / abs_mean if abs_mean != 0 else 0
            margin_factor = max_value / mean_sqrt_abs if mean_sqrt_abs != 0 else 0
            form_factor = rms / abs_mean if abs_mean != 0 else 0
            skewness_factor = scipy.stats.skew(signal)  # 偏度因子

            # 组装特征为字典
            feature_values = {
                "CrestFactor": crest_factor,
                "KurtosisIndicator": kurtosis_indicator,
                "ImpulseFactor": impulse_factor,
                "MarginFactor": margin_factor,
                "FormFactor": form_factor,
                "SkewnessFactor": skewness_factor,
            }

            # 将特征保存为 DataFrame
            feature_df = pd.DataFrame([feature_values], index=[feature_name])
            feature_df_sum = pd.concat([feature_df_sum, feature_df])

        return feature_df_sum

    def calculate_fft_band_features(self, state_Parameter, band_num, cutoff=0.9):
        """
        计算 FFT 分频段的特征
        :param state_Parameter: 需要计算特征的状态参数（如速度、扭矩等）
        :param band_num: 频段数
        :param band_width: 每个频段的宽度（频率点数）
        :param cutoff: 高通滤波器的截止频率（用于去趋势）
        :return: 一个合并后的特征集，DataFrame形式
        """
        feature_df_sum = pd.DataFrame()

        for feature_name in state_Parameter:
            signal = self.dataframe[feature_name].values

            # 去趋势
            signal = highpass_butterworth(signal, fs=self.sampling_rate,cutoff=cutoff)
            signal = signal - np.mean(signal)

            signal_fft = np.fft.fft(signal)
            freq_resolution = self.sampling_rate / len(signal)  # 频率分辨率
            effective_points = len(signal) // 2  # 有效频率点数（Nyquist频率范围）
            band_width = effective_points // band_num  # 动态计算每段频点数

            feature_values = {}

            # 分频段计算特征
            for i in range(band_num):
                mag = np.abs(signal_fft)[6 + (i * band_width): 6 + ((i + 1) * band_width)]  # 幅值
                freq = np.fft.fftfreq(len(signal), 1 / self.sampling_rate)[6 + (i * band_width): 6 + ((i + 1) * band_width)]
                ps = mag ** 2 / band_width  # 功率谱
                fc = np.sum(freq * ps) / np.sum(ps) if np.sum(ps) != 0 else 0  # 重心频率
                mf = np.mean(ps)  # 平均频率
                ef = np.sum(mag ** 2)  # 能量
                vf = np.sum((freq - fc) ** 2 * ps) / np.sum(ps) if np.sum(ps) != 0 else 0  # 频率方差

                # 添加特征到字典
                feature_values[f"Band_{i + 1}_CenterFreq"] = fc
                feature_values[f"Band_{i + 1}_MeanFreq"] = mf
                feature_values[f"Band_{i + 1}_Energy"] = ef
                feature_values[f"Band_{i + 1}_FreqVariance"] = vf

            # 将特征保存为 DataFrame
            feature_df = pd.DataFrame([feature_values], index=[feature_name])
            feature_df_sum = pd.concat([feature_df_sum, feature_df])

        return feature_df_sum

