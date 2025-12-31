from mmdet3d.registry import MODELS
from mmengine.model import BaseModule
from torch import nn as nn
import torch


@MODELS.register_module()
class FFM(nn.Module):
    def __init__(self, in_channel, out_channel, p):
        super().__init__()
        self.conv1 = nn.Conv2d(in_channel, out_channel, kernel_size=3, stride=1, padding=1)
        self.bn1 = nn.BatchNorm2d(out_channel)
        self.conv2 = nn.Conv2d(out_channel, out_channel, kernel_size=3, stride=1, padding=1)
        self.bn2 = nn.BatchNorm2d(out_channel)
        self.relu = nn.ReLU()
        # Introduce a learnable weight for the fusion
        self.fusion_weight = nn.Parameter(torch.ones(1))  # Learnable weight to control fusion importance
        self.dropout = nn.Dropout2d(p=p)

    def forward(self, batched_canvas):
        batched_canvas1 = batched_canvas[0]
        batched_canvas2 = batched_canvas[1]
        # 拼接特征
        combined_features = torch.cat([batched_canvas1, batched_canvas2], dim=1)

        # 基础特征融合
        x1 = self.dropout(self.relu(self.bn1(self.conv1(combined_features))))  # (batch_size, out_channel, height, width)
        x2 = self.relu(self.bn2(self.conv2(x1)) + self.conv1(combined_features))  # 残差连接
        #
        m1 = (batched_canvas1 * batched_canvas2).sum(dim=1, keepdim=True)  # (bs, 1, y_l, x_l)
        F1 = torch.sigmoid(m1)  # (bs, 1, y_l, x_l)
        F = self.fusion_weight * F1 * x2

        return F
