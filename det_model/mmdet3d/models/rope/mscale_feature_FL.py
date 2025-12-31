from mmdet3d.registry import MODELS
from mmengine.model import BaseModule
from torch import nn as nn
import torch


@MODELS.register_module()
class MSFL(nn.Module):
    def __init__(self, in_channel, out_channels=[0, 1, 2]):
        super().__init__()

        # 定义不同膨胀率的卷积层 (膨胀率1, 2, 4)
        self.dilated_conv1 = nn.Conv2d(in_channel, out_channels[0], kernel_size=3, stride=1, padding=1, dilation=1)
        self.bn1 = nn.BatchNorm2d(out_channels[0])
        
        self.dilated_conv2 = nn.Conv2d(out_channels[1], out_channels[1], kernel_size=3, stride=1, padding=2, dilation=2)
        self.bn2 = nn.BatchNorm2d(out_channels[1])
        
        self.dilated_conv4 = nn.Conv2d(out_channels[2], out_channels[2], kernel_size=3, stride=1, padding=4, dilation=4)
        self.bn3 = nn.BatchNorm2d(out_channels[2])

        # 激活函数
        self.relu = nn.ReLU()

        self.conv1 = nn.Conv2d(in_channel, out_channels[0], kernel_size=1)
        self.bn = nn.BatchNorm2d(out_channels[0])
        self.conv2 = nn.Conv2d(out_channels[0], out_channels[1], kernel_size=1)
        self.conv4 = nn.Conv2d(out_channels[1], out_channels[2], kernel_size=1)
        

    def forward(self, x):
        outs = []
        # 膨胀卷积处理，逐步加大感受野
        # 膨胀率为1
        fd1 = self.relu(self.bn1(self.dilated_conv1(x)))  # (batch_size, out_channel, height, width)
        x = self.relu(self.bn(self.conv1(x)))
        k1 = torch.sigmoid(fd1 * x) 
        F1 = fd1 * k1

        outs.append(F1)

        Fx1 = torch.cat([x, F1], dim=1)

        # 膨胀率为2
        fd2 = self.relu(self.bn2(self.dilated_conv2(Fx1)))  # (batch_size, out_channel, height, width)
        # q2 = self.conv2(F1)
        k2 = torch.sigmoid(fd2 * Fx1) 
        F2 = fd2 * k2

        outs.append(F2)

        Fx12 = torch.cat([x, F1, F2], dim=1)

        # 膨胀率为4
        fd4 = self.relu(self.bn3(self.dilated_conv4(Fx12)))  # (batch_size, out_channel, height, width)
        # q4 = self.conv4(F2)
        k4 = torch.sigmoid(fd4 * Fx12) 
        F4 = fd4 * k4

        outs.append(F4)
        # F = [F1, F2, F4]
        # return F
        return tuple(outs)