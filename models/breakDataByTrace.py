import os
import re
import time
import numpy as np
import pandas as pd
from glob import glob
import cufflinks as cf
import plotly.io as pio
from datetime import timedelta
cf.set_config_file(offline=True)
from datetime import datetime, date, time



class SplitWaveData():
    def __init__(self, trace_file_path, directory_path, output_path):
        self.trace_file_path = trace_file_path
        self.directory_path =  directory_path
        self.output_path = output_path

    @staticmethod
    def search_trace(trace_file_path, tag):
        try:
            column_list = ['device', 'date', 'time', 'status_code', 'motion', 'status_type', 'port', 'layers',
                           'axis_r_type', 'action', 'speed', 'servodata_encode', 'empty1', 'empty2']
            df_trace = pd.read_csv(trace_file_path, sep=',', header=14, names=column_list, index_col=None)
            servodata_encode = df_trace['servodata_encode'].dropna()
            hashcode = servodata_encode.drop_duplicates()
            if tag == 1:
                return hashcode
            else:
                return df_trace
        except PermissionError as e:
            print(f"PermissionError: {e}")
            return None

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


    

    """
    切RR、RL波段绘图
    根据配置文件时间戳画图有问题，时间戳提前了
    算校准时间，得到校准的时间戳后画图。
    校准时间差为：配置文件end时间戳 与 这个时间点后第一个0对应的时间戳
    校准开始时间=配置文件开始时间+时间差
    校准结束时间=配置文件开始时间+时间差
    """
    def draw_graph_4(self):
        trace_file_path = self.trace_file_path
        directory_path = self.directory_path
        output_path = self.output_path
        df_trace = self.search_trace(trace_file_path, 0)
        # 取满足条件的前两条记录
        filtered_df = df_trace[(~df_trace['servodata_encode'].isna()) &
                               (df_trace['status_type'] == 12) &
                               (df_trace['port'] == 123) &
                               (df_trace['axis_r_type'] == 2)]

        hashcodes = filtered_df['servodata_encode'].drop_duplicates()

        # 创建一个新的DataFrame来保存结果
        result_df = pd.DataFrame(columns=['code', 'layers', 'min_rr', 'max_rr', 'min_rl', 'max_rl'])

        #  Series其中包含所有文件的属性名
        for attr_name in hashcodes:
            # 遍历文件夹中的所有txt文件
            for filename in os.listdir(directory_path):
                # 解析文件名获取日期和属性名
                parts = filename.split('_')
                hash_value = parts[-1].split('.')[0]  # 去掉.txt后缀

                if hash_value == attr_name:
                    # 定位信息
                    trace_data = filtered_df[df_trace['servodata_encode'] == attr_name]
                    date = trace_data['date'].iloc[0]
                    start_time = trace_data['time'].iloc[0]
                    end_time = trace_data['time'].iloc[1]

                    format_str = "%Y/%m/%d"
                    date = datetime.strptime(date, format_str).date()
                    start_time = datetime.strptime(start_time, "%H:%M:%S").time()
                    end_time = datetime.strptime(end_time, "%H:%M:%S").time()

                    # 配置文件时间戳
                    combined_datetime0 = datetime.combine(date, start_time)
                    combined_datetime1 = datetime.combine(date, end_time)

                    # 校准时间戳计算前加载数据---计算时间戳后第一个0出现的时间
                    file_path = os.path.join(directory_path, filename)
                    data = self.dataload(file_path)
                    filtered_data = data[(data.index > combined_datetime1)]

                    # 找到第一个0出现的索引、计算时间差值，单位为秒、前面已计算出的时间差值转换为timedelta
                    first_zero_index = filtered_data[filtered_data['Speed_RR'] == 0].index[0]
                    # first_zero_index = filtered_data[filtered_data['Speed_RR'] == 0].index[30]
                    time_diff_seconds = (first_zero_index - combined_datetime1).total_seconds()
                    time_diff_timedelta = timedelta(seconds=time_diff_seconds)

                    # 校准的时间戳
                    calibration_time_datetime0 = combined_datetime0 + time_diff_timedelta
                    calibration_time_datetime1 = first_zero_index

                    # 打开文件并读取内容
                    file_path = os.path.join(directory_path, filename)
                    data = self.dataload(file_path)
                    data_filter = data[
                        (data.index >= calibration_time_datetime0) & (data.index <= calibration_time_datetime1)]


                    #画图辅助
                    fig1 = data_filter.iplot(kind='line', title=filename, asFigure=True)
                    html_filename = f"{filename}.html"
                    #fig1.write_html(output_path + html_filename)


                    min_RR = data_filter['Speed_RR'].min(numeric_only=True)
                    max_RR = data_filter['Speed_RR'].max(numeric_only=True)
                    min_RL = data_filter['Speed_RL'].min(numeric_only=True)
                    max_RL = data_filter['Speed_RL'].max(numeric_only=True)

                    # 创建一行数据，将'layers'、attr_name、min_values和max_values添加进去
                    row = {'code': attr_name, 'layers': trace_data['layers'].values[0], 'min_rr': min_RR,
                           'max_rr': max_RR, 'min_rl': min_RL, 'max_rl': max_RL}

                    result_df = result_df.append(row, ignore_index=True)
                    #result_df.to_csv(output_path+'Speed95_result.csv', index=False)
                    test = 1

    """
    切Z和TH等波段
    切片的逻辑是除去第一个和最后一个start-end对
    每一个start-end对开始时间和结束时间对应于
    Z轴开始时间（开始时间完全对应）和结束时间（时间戳往前索引，第一个非0的时间戳）
    其中，取片等待比较特殊，这里不做处理
    """
    def draw_graph_6(self):
        trace_file_path = self.trace_file_path
        directory_path = self.directory_path
        output_path = self.output_path
        df_trace = self.search_trace(trace_file_path, 0)

        hashcodes = df_trace['servodata_encode'].drop_duplicates()

        # 创建一个新的DataFrame来保存结果
        result_df = pd.DataFrame(
            columns=['code', 'layers', 'min_z1', 'max_z1', 'min_z2', 'max_z2', 'min_x', 'max_x', 'min_th',
                             'max_th'])

        #  Series其中包含所有文件的属性名
        for attr_name in hashcodes:
            # 遍历文件夹中的所有txt文件
            for filename in os.listdir(directory_path):
                # 解析文件名获取日期和属性名
                parts = filename.split('_')
                hash_value = parts[-1].split('.')[0]  # 去掉.txt后缀

                time0 = []
                time1 = []
                code = []
                if hash_value == attr_name:
                    # 定位信息

                    trace_data = df_trace[df_trace['servodata_encode'] == attr_name]
                    trace_data['time_all'] = trace_data['date'] + ' ' + trace_data['time']

                    tag = 0
                    for index, row in enumerate(trace_data.iterrows()):
                        if index > 0 and index < len(trace_data) - 2:  # 跳过开头start-end和结尾start-end
                            next_row = trace_data.iloc[index + 1]
                            if row[1]['action'] == "Start" and next_row['action'] == "End":
                                date_format = '%Y/%m/%d %H:%M:%S'
                                time0 = datetime.strptime(row[1]['time_all'], date_format)
                                time1 = datetime.strptime(next_row['time_all'], date_format)

                                # 校准时间戳计算前加载数据---计算时间戳后第一个0出现的时间
                                file_path = os.path.join(directory_path, filename)
                                data = self.dataload(file_path)
                                filtered_data = data[(data.index < time1)]

                                first_non_zero_index = filtered_data.iloc[::-1]['Speed_Z1'].ne(0).idxmax()

                                # 校准的时间戳
                                calibration_time_datetime0 = time0
                                calibration_time_datetime1 = first_non_zero_index
                                data_filter = data[(data.index >= calibration_time_datetime0) & (
                                                    data.index <= calibration_time_datetime1)]

                                min_Z1 = data_filter['Speed_Z1'].min(numeric_only=True)
                                max_Z1 = data_filter['Speed_Z1'].max(numeric_only=True)
                                min_Z2 = data_filter['Speed_Z2'].min(numeric_only=True)
                                max_Z2 = data_filter['Speed_Z2'].max(numeric_only=True)
                                min_X = data_filter['Speed_X'].min(numeric_only=True)
                                max_X = data_filter['Speed_X'].max(numeric_only=True)
                                min_TH = data_filter['Speed_TH'].min(numeric_only=True)
                                max_TH = data_filter['Speed_TH'].max(numeric_only=True)

                                if min_Z1 is not None and not np.isnan(min_Z1):  # 确保min_Z1既非None也非NaN
                                    row = {'code': attr_name,
                                            'layers': f"{row[1]['port']}+{row[1]['layers']}",
                                            'min_z1': min_Z1, 'max_z1': max_Z1, 'min_z2': min_Z2,
                                            'max_z2': max_Z2,
                                            'min_x': min_X, 'max_x': max_X, 'min_th': min_TH, 'max_th': max_TH}
                                    result_df = result_df.append(row, ignore_index=True)

                                    # 画图辅助
                                    tag = tag + 1
                                    fig1 = data_filter.iplot(kind='line', title=filename, asFigure=True)
                                    # html_filename = f"{attr_name}and{row['layers']}and{tag}.html"
                                    html_filename = f"{tag}and{attr_name}and{row['layers']}.html"
                                    #result_df.to_csv(output_path+'Speed90_Z轴_result.csv', index=False)
                                    #fig1.write_html(output_path + html_filename)
        return result_df

    """
    对Z、TH波段轴结果进行分析：
    承接draw_graph_6()函数的输出结果，接着分析
    切出特定的Aport口转到Bport口的数据
    算Aport口的C层转到Bport口的D层，层差C-D   
    """
    def preprocess_z_data(self):
        df = self.draw_graph_6()
        df[['A', 'B']] = df['layers'].str.split('+', expand=True)
        df['B'] = pd.to_numeric(df['B'])

        filtered_df = df[(df['A'] == '121') & (df['A'].shift(-1) == '124')]
        code_set = set(filtered_df['code'])
        result = df[(df['code'].isin(code_set)) & ((df['A'] == '121') | (df['A'] == '124'))]

        grouped = result.groupby('code')
        counts = grouped.size()
        valid_codes = counts[counts == 2].index
        result_final = result[result['code'].isin(valid_codes)]

        result_final['order'] = range(len(result_final))
        result_final['C'] = (result_final['order'] % 2 == 0) * 0 + (result_final['order'] % 2 == 1) * (result_final['B'] - result_final['B'].shift(1))
        #result_final.to_csv('121-124_differences.csv')

        return result_final




if __name__ == '__main__':

    trace_file_path = r'D:\Jupyter\10.B17\start\data\FPHT02-OVEN-RB1\#FPHT02-OVEN-RB1+Trace.csv'
    directory_path = r'D:\Jupyter\10.B17\start\data\FPHT02-OVEN-RB1'
    output_path = r'D:\Jupyter\10.B17\start\result/'
    split_wave_data = SplitWaveData(trace_file_path, directory_path, output_path)
    split_wave_data.draw_graph_4()
    #split_wave_data.draw_graph_6()
    #split_wave_data.preprocess_z_data()


