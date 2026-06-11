import torch.nn as nn
import torch


class LSTMAutoencoder(nn.Module):
    def __init__(self, input_dim=28, hidden_dim=64, num_layers=2, dropout=0.1):
        """
        LSTM自编码器，用于替代CAE模型
        Args:
            input_dim: 输入特征维度（对应CAE中的28个特征）
            hidden_dim: LSTM隐藏层维度
            num_layers: LSTM层数
            dropout: Dropout比率
        """
        super(LSTMAutoencoder, self).__init__()
        
        # 编码器
        self.encoder = nn.LSTM(
            input_dim, 
            hidden_dim, 
            num_layers, 
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0
        )
        
        # 解码器 - hidden_dim 需要与编码器匹配
        self.decoder = nn.LSTM(
            hidden_dim, 
            hidden_dim,  # 改为 hidden_dim，与编码器匹配
            num_layers, 
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0
        )
        
        # 输出层：将 hidden_dim 映射回 input_dim
        self.output_layer = nn.Linear(hidden_dim, input_dim)
        
        # 瓶颈层（可选，进一步压缩）
        self.bottleneck = nn.Linear(hidden_dim, hidden_dim // 2)
        self.expand = nn.Linear(hidden_dim // 2, hidden_dim)
        
    def forward(self, x):
        """
        前向传播
        Args:
            x: (batch_size, 1, input_dim) - 与CAE输入格式兼容
        Returns:
            decoded: (batch_size, 1, input_dim) - 与CAE输出格式兼容
        """
        # x: (batch_size, 1, input_dim)
        # LSTM需要 (batch_size, seq_len, input_dim)，这里seq_len=1
        
        # 编码
        encoded, (hidden, cell) = self.encoder(x)
        # encoded: (batch_size, 1, hidden_dim)
        # hidden: (num_layers, batch_size, hidden_dim)
        
        # 解码（使用最后一个隐状态作为初始状态）
        # 使用最后一个编码输出作为解码器输入
        decoder_input = encoded[:, -1:, :]  # 取最后一个时间步 (batch_size, 1, hidden_dim)
        decoded, _ = self.decoder(decoder_input, (hidden, cell))
        # decoded: (batch_size, 1, hidden_dim)
        
        # 通过输出层映射回 input_dim
        decoded = self.output_layer(decoded)  # (batch_size, 1, input_dim)
        
        return decoded
    
    def reconstruct(self, x):
        """重构输入，用于异常检测"""
        decoded = self.forward(x)
        return decoded


if __name__ == "__main__":
    # 测试LSTMAutoencoder
    LSTM_AE = LSTMAutoencoder(input_dim=28, hidden_dim=64, num_layers=2)
    noise = torch.randn(32, 1, 28)
    lstm_output = LSTM_AE.forward(noise)
    print(f"LSTM Autoencoder output shape: {lstm_output.shape}")

