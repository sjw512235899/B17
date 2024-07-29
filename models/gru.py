#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/4/22 10:06
# @Author  : 
# @ProjectName :PyCharm
# @File    : gru.py
# @Description : GRU 模型代码
import torch
from torch import device


class GRU(torch.nn.Module):
    def __init__(self, hidden_size, num_layers,device):
        super().__init__()
        self.input_size = 1
        self.hidden_size = hidden_size
        self.num_layers = num_layers
        self.output_size = 1
        self.num_directions = 1
        self.gru = torch.nn.GRU(self.input_size, self.hidden_size, self.num_layers, batch_first=True)
        self.linear = torch.nn.Linear(self.hidden_size, self.output_size)
        self.device = device

    def forward(self, input_seq):
        batch_size, seq_len = input_seq.shape[0], input_seq.shape[1]
        h_0 = torch.randn(self.num_directions * self.num_layers, batch_size, self.hidden_size).to(self.device)
        # output(batch_size, seq_len, num_directions * hidden_size)
        output, _ = self.gru(input_seq, (h_0))
        pred = self.linear(output)
        pred = pred[:, -1, :]
        return pred