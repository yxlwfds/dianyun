from mmengine.model import BaseModule
from torch import nn as nn
import torch
from mmdet3d.registry import MODELS

@MODELS.register_module()
class SAFF(nn.Module):
    def __init__(self, in_channels, out_channel, p):
        super().__init__()
        self.gap = nn.AdaptiveAvgPool2d(1)  # 全局平均池化
        # 为每个尺度生成尺度权重
        self.scale_weights1 = nn.Conv2d(in_channels[0], in_channels[0], kernel_size=1)
        self.scale_weights2 = nn.Conv2d(in_channels[1], in_channels[1], kernel_size=1)
        self.scale_weights3 = nn.Conv2d(in_channels[2], in_channels[2], kernel_size=1)
        # 降通道到目标维度
        self.conv_reduce = nn.Conv2d(sum(in_channels), out_channel, kernel_size=1)
        self.bn = nn.BatchNorm2d(out_channel)  # 添加BN层
        self.relu = nn.ReLU()  # 添加ReLU层
        self.dropout = nn.Dropout2d(p=p)  # 添加Dropout层

    def forward(self, F):
        F1 = F[0]
        F2 = F[1]
        F4 = F[2]
        # 对每个尺度特征进行 GAP
        # gap_F1 = self.gap(F1)  # (batch_size, in_channels[0], 1, 1)
        # gap_F2 = self.gap(F2)  # (batch_size, in_channels[1], 1, 1)
        # gap_F4 = self.gap(F4)  # (batch_size, in_channels[2], 1, 1)
        
        # 通过 1x1 卷积生成尺度权重
        weight1 = torch.sigmoid(self.scale_weights1(F1))  # (batch_size, in_channels[0], 1, 1)
        weight2 = torch.sigmoid(self.scale_weights2(F2))  # (batch_size, in_channels[1], 1, 1)
        weight3 = torch.sigmoid(self.scale_weights3(F4))  # (batch_size, in_channels[2], 1, 1)

        # 按尺度权重调整特征
        F1 = F1 * weight1  # (batch_size, in_channels[0], h, w)
        F2 = F2 * weight2  # (batch_size, in_channels[1], h, w)
        F4 = F4 * weight3  # (batch_size, in_channels[2], h, w)

        # 按通道维度拼接
        F = torch.cat([F1, F2, F4], dim=1)  # (batch_size, sum(in_channels), h, w)

        # 通道降维
        F = self.dropout(self.relu(self.bn(self.conv_reduce(F))))  # (batch_size, out_channels, h, w)
        return [F]