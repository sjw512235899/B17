#!/usr/bin/env python
# -*- coding: utf-8 -*-
import pandas as pd
import os
import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif']=['SimHei']  # 用来正常显示中文标签
plt.rcParams['axes.unicode_minus']=False  # 用来正常显示负号
from scipy.stats import pearsonr

class Model_Rsb011222():
    def __init__(self,df,feature_dir_path,feature_csv_name,feature_axis,speed_threshold,torque_threshold,position_threshold,logger):
        # df.set_index("eventtime",inplace=True)
        self.df = df[['speed', 'torque', 'position']].astype(float)
        self.feature_data_path = feature_dir_path
        self.feature_csv_name = feature_csv_name.split('_')

        #正样本特征路径
        self.positive_feature_path = os.path.join(self.feature_data_path,self.feature_csv_name[0])
        self.positive_feature2_path = os.path.join(self.feature_data_path,self.feature_csv_name[3])
        #修膜特征路径
        self.rm_feature1_path = os.path.join(self.feature_data_path,self.feature_csv_name[1])
        self.rm_feature2_path = os.path.join(self.feature_data_path,self.feature_csv_name[2])
        self.rm_feature3_path = os.path.join(self.feature_data_path,self.feature_csv_name[5])
        self.positive_feature3_path = os.path.join(self.feature_data_path,self.feature_csv_name[4])


        self.feature_axis = feature_axis.split('_')

        # 读取正样本特征数据样本
        self.positive_feature_data = pd.read_csv(self.positive_feature_path, index_col='Time')
        self.positive_feature2_data = pd.read_csv(self.positive_feature2_path, index_col='Time')
        self.positive_feature3_data = pd.read_csv(self.positive_feature3_path, index_col='Time')
        # 读取修膜特征数据样本
        self.rm_feature1_data = pd.read_csv(self.rm_feature1_path, index_col='Time')
        self.rm_feature2_data = pd.read_csv(self.rm_feature2_path, index_col='Time')
        self.rm_feature3_data = pd.read_csv(self.rm_feature3_path, index_col='Time')

        self.speed_threshold = speed_threshold
        self.torque_threshold = torque_threshold
        self.position_threshold = position_threshold

        self.logger = logger

    def data_repalce_zero(self,df):
        """
        -10~10之间的数据全部变为0
        :param df:
        :return:
        """
        # 替换某列数据（假设列名为 'column_name'）
        df.loc[(df[self.feature_axis[0]] > -10) & (df[self.feature_axis[0]] < 10), self.feature_axis[0]] = 0
        return df

    def extraction_feature(self,df):
        """
        对每个文件进行周期提取，返回周期列表
        :param df:
        :return: [f1,f2,f3,f4,f5,f6,f7,f8,f9]
        """
        speed = df[self.feature_axis[0]]
        row_before_set = set()  # 使用集合存储已经处理过的索引值
        period_range_list = []
        try:
            for idx, value in enumerate(speed):
                if (value != 0) and (idx - 300 > 0) and (idx not in row_before_set):
                    rows_before = speed.iloc[idx - 300: idx]
                    if (rows_before == 0).all():
                        start_idx = idx - 50
                        end_idx_found = False

                        for idx_ in range(idx, len(df)):
                            if (speed[idx_] == 0) and (idx_ + 350 < len(df)):
                                rows_after = speed.iloc[idx_ + 1: idx_ + 350]
                                if (rows_after == 0).all():
                                    end_idx = idx_ + 100
                                    period_range_df = df.iloc[start_idx: end_idx]
                                    period_range_list.append(period_range_df)
                                    row_before_set.update(period_range_df.index)
                                    end_idx_found = True
                                    break

                        if not end_idx_found:
                            break  # 如果没有找到结束索引，退出外部循环
            return period_range_list
        except Exception as e:
            self.logger.info(f"Rsb011222周期提取失败!:{e}")

    def feature_contrast(self,period_data,feature_data):
        """
        特征相关性分析
        :param period_data: 周期数据
        :param feature_data: 模板特征数据
        :return: 1：异常；0：正常；coefficient：特征相关性数值
        """
        period_row = period_data.shape[0]
        feature_row = feature_data.shape[0]
        if period_row >= feature_row:
            new_period = period_data[0:feature_row]
            new_postive_feature_data = feature_data
        else:
            new_period = period_data
            new_postive_feature_data = feature_data[0:period_row]

        # 获取速度特征时序图
        speed_data = new_period[self.feature_axis[0]]
        speed_postive_data = new_postive_feature_data[self.feature_axis[0]]
        speed_coefficient, speed_pvalue = pearsonr(speed_data.values, speed_postive_data.values)

        #获取扭矩特征时序图
        torque_data = new_period[self.feature_axis[1]]
        torque_postive_data = new_postive_feature_data[self.feature_axis[1]]
        torque_coefficient,torque_pvalue = pearsonr(torque_data.values, torque_postive_data.values)


        #获取位置特征时序图
        position_data = new_period[self.feature_axis[2]]
        position_postive_data = new_postive_feature_data[self.feature_axis[2]]
        position_coefficient, position_pvalue = pearsonr(position_data.values, position_postive_data.values)

        if ((speed_coefficient>self.speed_threshold) and (torque_coefficient>self.torque_threshold))\
            or ((speed_coefficient>self.speed_threshold) and (position_coefficient>self.position_threshold))\
            or ((torque_coefficient>self.torque_threshold) and (position_coefficient>self.position_threshold)):
            # print(speed_coefficient, torque_coefficient, position_coefficient)
            coefficient = max([speed_coefficient, torque_coefficient, position_coefficient])
            return 0,coefficient
        else:
            # print("****",speed_coefficient, torque_coefficient, position_coefficient)
            coefficient = min([speed_coefficient, torque_coefficient, position_coefficient])
            return 1,coefficient


    def translation_contrast(self,period,positive_feature_data):
        """
        根据实时数据长度，进行滑窗，长度为实时数据长度，步长为1，进行相关性分析
        :param period: 文件实时周期数据
        :param positive_feature_data: 模板特征数据
        :return: 设备正常，pred_th：诊断结果；
        """
        interval_len = len(period[self.feature_axis[0]])
        step = 1
        outlier = []
        try:
            for i in range(0, len(positive_feature_data[self.feature_axis[0]]) - interval_len + 1, step):
                interval_values = positive_feature_data[i:i + interval_len]
                device_status,pred = self.feature_contrast(period,interval_values)
                if float(pred) > self.speed_threshold:
                    return device_status,pred
                else:

                    outlier.append(pred)

            if len(outlier):
                pred = max(outlier)
                return "设备异常", pred
        except Exception as e:
            self.logger.info(f"滑窗方法数据异常{e}")


    def img_compare(self,period_list):
        """
        实时数据与特征模板的波形相关性分析
        :param period_list: 实时文件周期数据
        :return: 设备正常，pred_th：诊断结果；
        """
        pred_result = []
        for period in period_list:
            period = period[(period[self.feature_axis[0]] < -60) | (period[self.feature_axis[0]] > 60)]
            if len(period) :
                if len(period)>250 :
                    device_status,pred_th = self.feature_contrast(period,self.positive_feature_data)
                    if device_status:
                        device_status,pred_th = self.feature_contrast(period, self.positive_feature2_data)
                        if device_status:
                            device_status,pred_th =self.translation_contrast(period,self.positive_feature_data)
                            if device_status:

                                return "设备异常",pred_th
                            else:
                                pred_result.append(pred_th)
                        else:
                            pred_result.append(pred_th)
                    else:
                        pred_result.append(pred_th)
                else:
                    #修膜
                    device_status,pred_th = self.feature_contrast(period, self.rm_feature1_data)
                    if device_status:
                        device_status,pred_th = self.feature_contrast(period, self.rm_feature2_data)
                        if device_status:
                            device_status,pred_th =self.translation_contrast(period, self.rm_feature3_data)

                            if device_status:
                                device_status,pred_th = self.translation_contrast(period,self.positive_feature_data)
                                if device_status:
                                    return "设备异常",pred_th
                                else:
                                    pred_result.append(pred_th)
                            else:
                                pred_result.append(pred_th)
                        else:
                            pred_result.append(pred_th)
                    else:
                        pred_result.append(pred_th)

        if len(pred_result):
            pred = min(pred_result)
            return "设备正常", pred

    def run(self):

        #数据归零处理
        df = self.data_repalce_zero(self.df)
        # 提取数据周期性
        period_list = self.extraction_feature(df)
        #图像对比
        device_status,pred_th = self.img_compare(period_list)
        return device_status,pred_th



# def sort_key(path):
#     # 从路径中提取文件名，例如 'Servodata_RSB60R5_RunIndex_1.txt.gz' -> 'Servodata_RSB60R5_RunIndex_1'
#     filename = path.split('\\')[-1].split('.')[0]
#     # 提取文件名中的数字部分作为排序键，例如 '1'、'10'、'11'、'9'
#     index = int(filename.split('_')[-1])
#     return index
#
#
# if __name__ == '__main__':
#     csv_path = r'../../DATA/RSB011222/20240523/csv'
#     config_path = r'./config/config.yaml'
#     with open(config_path, 'r', encoding='utf-8') as file:
#         config_data = yaml.safe_load(file)
#     feature_dir_path = config_data['Feature']['featuredirpath']
#     feature_csv_name = config_data['Feature']['feature_csv_name']
#     feature_axis = config_data['Feature']['featureaxis']
#     speed_threshold = config_data['Feature']['speedthreshold']
#     torque_threshold = config_data['Feature']['torquethreshold']
#     position_threshold = config_data['Feature']['positionthreshold']
#
#     csv_list = sorted(glob.glob(os.path.join(csv_path,'*.csv')),key=sort_key)
#     for csv_path in csv_list:
#         print(csv_path)
#         # csv_root = os.path.join(csv_path,csv)
#         df = pd.read_csv(csv_path,index_col='Time')
#         df.rename(columns=str.lower, inplace=True)
#         Model_Rsb011222(df,feature_dir_path,feature_csv_name,feature_axis,speed_threshold,torque_threshold,position_threshold).run()