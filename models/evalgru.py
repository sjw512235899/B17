#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/4/23 11:18
# @Author  :
# @ProjectName :PyCharm
# @File    : evalgru.py
# @Description :调用gru模型查看预测效果
import math
import os

import numpy as np
import pandas as pd
import torch
from torch.utils.data import DataLoader, Dataset

from main.app import configData
from models.gru import GRU
import  warnings
warnings.filterwarnings('ignore')

class MyDataset(Dataset):

    def __init__(self, data):
        self.data = data

    def __getitem__(self, idx):
        sample_data, sample_label = self.data[idx]  # 解包数据和标签
        return sample_data, sample_label

    def __len__(self):
        return len(self.data)


"""
1.接收一个csv实体==》数据处理==》转换成pd.series
2.建立一个模型实例
3.返回预测结果
4.画图比较
"""


class AcceptTestData:
    def __init__(self, path, batch_size, shuffle):

        self.data = path
        self.batch_size = batch_size
        self.shuffle = shuffle
        self.np_max = None
        self.np_min = None

    def convertData(self):
        # test_data = pd.read_csv(self.data, index_col='Time')
        test_data = self.data
        # 这一步移到了app.py文件里面
        # test_data = test_data[(test_data['speed'] > float(25)) | (test_data['speed'] < float(-25))].dropna()
        ts = pd.Series(test_data['torque'].values, index=test_data.index)

        # 计算最大值和最小值
        self.np_max = np.max(ts)
        self.np_min = np.min(ts)

        # 归一化处理
        norm_truth_data = (ts - self.np_min) / (self.np_max - self.np_min)

        # 处理成序列数据
        # seq = process(ts_norm, batch_size=32, shuffle=False, m=self.np_max, n=self.np_min)
        return norm_truth_data

    def processData(self, norm_truth_data):
        model_data = []  # 存储数据和标签数据
        # time_index = []  # 用来存储索引
        for i in range(len(norm_truth_data) - 6):
            truth_data = []
            truth_label = []
            for j in range(i, i + 6):
                x = [norm_truth_data[j]]
                truth_data.append(x)
            truth_label.append(norm_truth_data[i + 6])
            truth_data = torch.FloatTensor(truth_data)
            truth_label = torch.FloatTensor(truth_label).view(-1)
            model_data.append((truth_data, truth_label))
            # time_index.append(norm_truth_data.index[i])
        model_data = MyDataset(model_data)
        dataloader = DataLoader(dataset=model_data, batch_size=self.batch_size, shuffle=self.shuffle, num_workers=0,
                                drop_last=False)
        return dataloader

    def run(self):
        # 特征提取并归一化
        norm_truth_data = self.convertData()
        # 改变数据结构并存储位置dataloader
        data_loader = self.processData(norm_truth_data)
        return data_loader


# 模型类 包括构建模型 使用模型做预测
class EvaluateModel:
    def __init__(self, model_path, device, hidden_size, num_layers):
        self.model = GRU(hidden_size, num_layers, device).to(device)
        # 加载模型参数
        checkpoint = torch.load(model_path, map_location='cpu')
        self.model.load_state_dict(checkpoint)

    def evaluate(self, data_loader):
        # 使用模型进行预测
        device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        loss_list = []
        # true_labels = []
        criterion = torch.nn.MSELoss()
        lossCpu = None
        with torch.no_grad():
            countSum = 0
            countAbo = 0
            for batch_idx, (true_data, true_label) in enumerate(data_loader):
                true_data = true_data.to(device)
                true_label = true_label.to(device)
                prediction = self.model(true_data)
                loss = criterion(prediction, true_label)
                lossCpu = loss.cpu().numpy()  # 转换到CPU上进行索引操作

                if lossCpu > configData['EvalGru']['gru_threshold']:
                    countAbo += 1
                countSum += 1
                loss_list.append(lossCpu)
            raitoAbo = countAbo / countSum
            if raitoAbo > configData['EvalGru']['ratio']:
                state = '设备异常'
            else:
                state = '设备正常'
        logger.info(f'[PID {os.getpid()}] countAbo:{countAbo},countSum:{countSum},raitoAbo:{raitoAbo},state:{state}')
        return state, raitoAbo


class EvalGruRun:
    def __init__(self, df, model_path, device, gru_threshold):
        self.df = df
        self.model_path = model_path
        self.device = device
        self.evaluatemodel = EvaluateModel(self.model_path, self.device, hidden_size=10, num_layers=2)
        self.accepttestdata = AcceptTestData(self.df, batch_size=1, shuffle=False)
        self.gru_threshold = gru_threshold

    def run(self):
        # 实时数据集
        true_dataloader = self.accepttestdata.run()  # dataloader
        state, loss = self.evaluatemodel.evaluate(true_dataloader)
        return state, loss


