import pickle

import torch.nn as nn
import torch
import torch.nn.functional as F
class CAE(nn.Module):
    def __init__(self):
        super(CAE, self).__init__()
        # 编码器
        self.encoder = nn.Sequential(
            nn.Conv1d(1, 16, kernel_size=3, stride=2,padding=1),
            nn.ReLU(),
            nn.Conv1d(16, 8, kernel_size=3, stride=2, padding=1),
            nn.ReLU(),
            nn.Flatten(),
            nn.Linear(8 * 7, 16),  # 输出一维特征
            nn.Sigmoid(),
        )
        # 解码器
        self.decoder = nn.Sequential(
            nn.Linear(16, 8 * 7),  # 输入一维特征
            nn.ReLU(),
            nn.Unflatten(1, (8, 7)),
            nn.ConvTranspose1d(8, 16, kernel_size=3, stride=2, padding=1, output_padding=1),
            nn.ReLU(),
            nn.ConvTranspose1d(16, 1, kernel_size=3, stride=2, padding=1, output_padding=1),
            nn.Sigmoid(),
        )
    def forward(self, x):
        encoded = self.encoder(x)
        decoded = self.decoder(encoded)
        return decoded


# class CAE(nn.Module):
#     def __init__(self):
#         super(CAE, self).__init__()
#
#         # 编码器
#         self.encoder = nn.Sequential(
#             nn.Conv1d(1, 16, kernel_size=3, stride=2, padding=1),
#             nn.ReLU(),
#             nn.Conv1d(16, 8, kernel_size=3, stride=2, padding=1),
#             nn.ReLU(),
#             nn.Flatten(),
#             nn.Linear(8 * 7, 16),  # 输出一个潜在向量的均值和对数方差
#         )
#
#         # 用于输出潜在空间的均值和对数方差
#         self.fc_mu = nn.Linear(16, 8)  # 潜在空间均值
#         self.fc_log_var = nn.Linear(16, 8)  # 潜在空间的对数方差
#
#         # 解码器
#         self.decoder_fc = nn.Linear(8, 8 * 7)  # 从潜在空间的样本解码
#         self.decoder = nn.Sequential(
#             nn.ReLU(),
#             nn.Unflatten(1, (8, 7)),
#             nn.ConvTranspose1d(8, 16, kernel_size=3, stride=2, padding=1, output_padding=1),
#             nn.ReLU(),
#             nn.ConvTranspose1d(16, 1, kernel_size=3, stride=2, padding=1, output_padding=1),
#             nn.Sigmoid(),
#         )
#
#     def encode(self, x):
#         h = self.encoder(x)
#         mu = self.fc_mu(h)  # 均值
#         log_var = self.fc_log_var(h)  # 对数方差
#         return mu, log_var
#
#     def reparameterize(self, mu, log_var):
#         std = torch.exp(0.5 * log_var)  # 标准差
#         eps = torch.randn_like(std)  # 从标准正态分布中采样
#         return mu + eps * std  # 通过重参数化技巧来采样
#
#     def decode(self, z):
#         h = self.decoder_fc(z)
#         x_reconstructed = self.decoder(h)
#         return x_reconstructed
#
#     def forward(self, x):
#         mu, log_var = self.encode(x)  # 编码
#         z = self.reparameterize(mu, log_var)  # 从潜在空间中采样
#         x_reconstructed = self.decode(z)  # 解码
#         return x_reconstructed, mu, log_var
#
#     def loss_function(self, recon_x, x, mu, log_var):
#         # 计算重构损失
#         recon_loss = F.mse_loss(recon_x, x, reduction='sum')
#
#         # 计算KL散度
#         # 这是 VAE 中的正则化项，用于让潜在空间的分布接近标准正态分布
#         kl_div = -0.5 * torch.sum(1 + log_var - mu.pow(2) - log_var.exp())
#
#         # 返回总损失
#         return recon_loss + kl_div
#
#     def loss_functiont(self, recon_x, x, mu, log_var):
#         # 计算重构损失
#         recon_loss = F.mse_loss(recon_x, x, reduction='none')
#
#         # 计算KL散度
#         # 这是 VAE 中的正则化项，用于让潜在空间的分布接近标准正态分布
#         kl_div = -0.5 * torch.sum(1 + log_var - mu.pow(2) - log_var.exp())
#
#         # 返回总损失
#         return recon_loss
if __name__ == "__main__":
    CAE = CAE()
    noise = torch.randn(32, 1, 28)
    encoded = CAE.forward(noise)
    print(encoded.shape)