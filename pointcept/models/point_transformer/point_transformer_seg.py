"""
Point Transformer V1 for Semantic Segmentation

Might be a bit different from the original paper

Author: Xiaoyang Wu (xiaoyang.wu.cs@gmail.com)
Please cite our work if the code is helpful to you.
"""

import torch
import torch.nn as nn
import einops
import pointops

from pointcept.models.builder import MODELS
from .utils import LayerNorm1d
import torch.nn.functional as F

class TransitionDown(nn.Module):
    def __init__(self, in_planes, out_planes, stride=1, nsample=16):
        super().__init__()
        self.stride, self.nsample = stride, nsample
        if stride != 1:
            self.linear = nn.Linear(3 + in_planes, out_planes, bias=False)
            self.pool = nn.MaxPool1d(nsample)
        else:
            self.linear = nn.Linear(in_planes, out_planes, bias=False)
        self.bn = nn.BatchNorm1d(out_planes)
        self.relu = nn.ReLU(inplace=True)

    def forward(self, pxof):
        p, x, o, fpfh = pxof  # (n, 6), (n, c), (b)
        # coord, fpfh = p[:, :3], p[:, 3:]
        # coord = coord.contiguous()

        if self.stride != 1:
            n_o, count = [o[0].item() // self.stride], o[0].item() // self.stride
            for i in range(1, o.shape[0]):
                count += (o[i].item() - o[i - 1].item()) // self.stride
                n_o.append(count)
            n_o = torch.cuda.IntTensor(n_o)

            idx = pointops.farthest_point_sampling(p, o, n_o)  # 采样基于坐标
            n_coord = p[idx.long(), :]
            n_fpfh = fpfh[idx.long(), :]
            # n_p = torch.cat([n_coord, n_fpfh], dim=1)

            x, _ = pointops.knn_query_and_group(
                x,
                p,       # 只用坐标找邻居
                offset=o,
                new_xyz=n_coord,
                new_offset=n_o,
                nsample=self.nsample,
                with_xyz=True,
            )
            x = self.relu(self.bn(self.linear(x).transpose(1, 2).contiguous()))
            x = self.pool(x).squeeze(-1)
            p, o, fpfh = n_coord, n_o, n_fpfh
        else:
            x = self.relu(self.bn(self.linear(x)))
        return [p, x, o, fpfh]

class TransitionUp(nn.Module):
    def __init__(self, in_planes, out_planes=None):
        super().__init__()
        if out_planes is None:
            self.linear1 = nn.Sequential(
                nn.Linear(2 * in_planes, in_planes),
                nn.BatchNorm1d(in_planes),
                nn.ReLU(inplace=True),
            )
            self.linear2 = nn.Sequential(
                nn.Linear(in_planes, in_planes), nn.ReLU(inplace=True)
            )
        else:
            self.linear1 = nn.Sequential(
                nn.Linear(out_planes, out_planes),
                nn.BatchNorm1d(out_planes),
                nn.ReLU(inplace=True),
            )
            self.linear2 = nn.Sequential(
                nn.Linear(in_planes, out_planes),
                nn.BatchNorm1d(out_planes),
                nn.ReLU(inplace=True),
            )

    def forward(self, pxo1, pxo2=None):
        if pxo2 is None:
            p1, x, o, fpfh1 = pxo1
            # coord1, fpfh1 = p1[:, :3], p1[:, 3:]
            x_tmp = []
            for i in range(o.shape[0]):
                if i == 0:
                    s_i, e_i, cnt = 0, o[0], o[0]
                else:
                    s_i, e_i, cnt = o[i - 1], o[i], o[i] - o[i - 1]
                x_b = x[s_i:e_i, :]
                x_b = torch.cat(
                    (x_b, self.linear2(x_b.sum(0, True) / cnt).repeat(cnt, 1)), 1
                )
                x_tmp.append(x_b)
            x = torch.cat(x_tmp, 0)
            x = self.linear1(x)
        else:
            p1, x1, o1, fpfh1 = pxo1
            p2, x2, o2, fpfh2 = pxo2
            # coord1, fpfh1 = p1[:, :3], p1[:, 3:]
            # coord2, fpfh2 = p2[:, :3], p2[:, 3:]
            # coord1 = coord1.contiguous()
            # coord2 = coord2.contiguous()

            x = self.linear1(x1) + pointops.interpolation(
                p2, p1, self.linear2(x2), o2, o1
            )
            # p = torch.cat([coord1, fpfh1], dim=1)  # 保持拼接
        return x

class FusedTransformerEdgeConvLayer(nn.Module):
    """融合的Transformer和EdgeConv层（MLP优化版本）"""
    def __init__(self, in_planes, out_planes, share_planes=8, nsample=16, fpfh_dim=33):
        super().__init__()
        self.mid_planes = mid_planes = out_planes // 1
        self.out_planes = out_planes
        self.share_planes = share_planes
        self.nsample = nsample
        self.fpfh_dim = fpfh_dim
        self.in_planes = in_planes
        
        # ========== Transformer分支的组件 ==========
        self.linear_q = nn.Linear(in_planes, mid_planes)
        self.linear_k = nn.Linear(in_planes, mid_planes)
        self.linear_v = nn.Linear(in_planes, out_planes)
        self.linear_p = nn.Sequential(
            nn.Linear(3, 3),
            LayerNorm1d(3),
            nn.ReLU(inplace=True),
            nn.Linear(3, out_planes),
        )
        self.linear_w = nn.Sequential(
            LayerNorm1d(mid_planes),
            nn.ReLU(inplace=True),
            nn.Linear(mid_planes, out_planes // share_planes),
            LayerNorm1d(out_planes // share_planes),
            nn.ReLU(inplace=True),
            nn.Linear(out_planes // share_planes, out_planes // share_planes),
        )
        self.softmax = nn.Softmax(dim=1)
        self.linear_d = nn.Sequential(
            nn.Linear(fpfh_dim, 1),
            LayerNorm1d(1),
            nn.ReLU(inplace=True),
            nn.Linear(1, 1),
            nn.Sigmoid()
        )
        
        # ========== EdgeConv分支的组件（MLP版本）==========
        # 用Linear替代Conv2d
        self.linear_edge = nn.Linear(in_planes * 2, out_planes, bias=False)
        self.bn_edge_1d = LayerNorm1d(out_planes)  # 用BN1d替代BN2d
        
        # GIM调制网络
        self.hyper = nn.Sequential(
            nn.Linear(fpfh_dim, out_planes * 2, bias=False),
            LayerNorm1d(out_planes * 2),
            nn.ReLU(),
            nn.Linear(out_planes * 2, out_planes * 2)
        )
        self.linear_fq = nn.Linear(fpfh_dim, fpfh_dim, bias=False)
        # AGFF
        self.gate1 = nn.Sequential(
            nn.Linear(fpfh_dim * 3, fpfh_dim, bias=False),
            LayerNorm1d(fpfh_dim),
            nn.Sigmoid()
        )
        self.gate2 = nn.Sequential(
            nn.Linear(fpfh_dim * 3, fpfh_dim, bias=False),
            LayerNorm1d(fpfh_dim),
            nn.Sigmoid()
        )
    def transformer_branch(self, x, x_k, p_r, fpfh, neighbor_fpfh, idx, p, o):
        """
        Transformer分支的计算
        Args:
            x: 中心点特征 (n, c)
            x_k: 邻域特征 (n, k, c)
            p_r: 相对位置 (n, k, 3)
            fpfh: 中心点FPFH (n, fpfh_dim)
            neighbor_fpfh: 邻域FPFH (n, k, fpfh_dim)
            idx: k-近邻索引
            p: 点云坐标 (n, 3)
            o: batch offset (b,)
        Returns:
            x_trans: Transformer输出 (n, out_planes)
        """
        # Query, Key处理
        x_q = self.linear_q(x)
        x_k_trans = self.linear_k(x_k)
        
        # Value处理（复用idx）
        x_v, _ = pointops.knn_query_and_group(
            self.linear_v(x),
            p,
            o,
            new_xyz=p,
            new_offset=o,
            idx=idx,
            nsample=self.nsample,
            with_xyz=False,
        )
        
        # 位置编码
        p_r_encoded = self.linear_p(p_r)
        
        # FPFH几何先验调制
        f_q = fpfh.unsqueeze(1).expand(-1, self.nsample, -1)  # (n, k, fpfh_dim)
        diff_f = neighbor_fpfh - f_q
        diff_f = self.linear_d(diff_f)  # (n, k, 1)
        
        # 计算attention权重
        r_qk = (
            (x_k_trans - x_q.unsqueeze(1)) 
            + einops.reduce(
                p_r_encoded, "n ns (i j) -> n ns j", reduction="sum", j=self.mid_planes
            )
        )
        
        w = self.linear_w(r_qk) * diff_f  # (n, k, out_planes // share_planes)
        w = self.softmax(w)
        
        # 聚合特征
        x_trans = torch.einsum(
            "n t s i, n t i -> n s i",
            einops.rearrange(x_v + p_r_encoded, "n ns (s i) -> n ns s i", s=self.share_planes),
            w,
        )
        x_trans = einops.rearrange(x_trans, "n s i -> n (s i)")
        
        return x_trans

    def edgeconv_branch(self, x, x_k, fpfh, neighbor_fpfh):
        """
        EdgeConv分支的计算（MLP优化版本）
        Args:
            x: 中心点特征 (n, c)
            x_k: 邻域特征 (n, k, c)
            fpfh: 中心点FPFH (n, fpfh_dim)
            neighbor_fpfh: 邻域FPFH (n, k, fpfh_dim)
        Returns:
            x_edge: EdgeConv输出 (n, out_planes)
        """
        # 构建边特征
        x_central = x.unsqueeze(1).expand(-1, self.nsample, -1)  # (n, k, c)
        edge_feature = torch.cat((x_k - x_central, x_central), dim=2)  # (n, k, 2c)
        
        # ===== 用MLP替代Conv2d，避免维度变换 =====
        x_edge = self.linear_edge(edge_feature)  # (n, k, out_planes)
        x_edge = self.bn_edge_1d(x_edge)
        x_edge = F.leaky_relu(x_edge, negative_slope=0.2)
        
        # AGFF
        f_q = fpfh.unsqueeze(1).expand(-1, self.nsample, -1)  # (n, k, fpfh_dim)
        fu_input = torch.cat([f_q, neighbor_fpfh, neighbor_fpfh-f_q], dim=-1)
        w1 = self.gate1(fu_input)
        w2 = self.gate2(fu_input)
        x_f = w1 * neighbor_fpfh + w2 * self.linear_fq(f_q)
        # ===== GIM调制（基于FPFH几何先验）=====
        modulation_params = self.hyper(x_f)  # (n, k, out_planes*2)
        gamma, beta = modulation_params.chunk(2, dim=-1)  # 各(n, k, out_planes)
        
        # 直接在(n, k, c)维度上调制，无需permute
        x_edge = gamma * x_edge + beta
        
        # Max pooling聚合
        x_edge = x_edge.max(dim=1)[0]  # (n, out_planes)
        
        return x_edge

    def forward(self, pxo_fpfh):
        p, x, o, fpfh = pxo_fpfh  # (n, 3), (n, c), (b), (n, fpfh_dim)
        p = p.contiguous()
        
        # ========== 共享的k-近邻计算（只计算一次）==========
        x_k_with_xyz, idx = pointops.knn_query_and_group(
            x, p, o, new_xyz=p, new_offset=o, nsample=self.nsample, with_xyz=True
        )
        p_r, x_k = x_k_with_xyz[:, :, 0:3], x_k_with_xyz[:, :, 3:]  # 分离位置和特征
        
        # 获取邻域FPFH（两个分支都需要）
        neighbor_fpfh, _ = pointops.knn_query_and_group(
            fpfh.contiguous(),
            p,
            o,
            new_xyz=p,
            new_offset=o,
            idx=idx,
            nsample=self.nsample,
            with_xyz=False,
        )
        
        # ========== 调用两个分支 ==========
        x_trans = self.transformer_branch(x, x_k, p_r, fpfh, neighbor_fpfh, idx, p, o)
        x_edge = self.edgeconv_branch(x, x_k, fpfh, neighbor_fpfh)
        
        return x_trans, x_edge


class Bottleneck(nn.Module):
    expansion = 1

    def __init__(self, in_planes, planes, share_planes=8, nsample=16):
        super(Bottleneck, self).__init__()
        self.linear1 = nn.Linear(in_planes, planes//2, bias=False)
        self.bn1 = nn.BatchNorm1d(planes//2)
        
        # 使用融合后的层
        self.fused_layer = FusedTransformerEdgeConvLayer(
            planes//2, planes, share_planes, nsample, fpfh_dim=33
        )
        
        # self.bn2 = nn.BatchNorm1d(planes//2)
        self.linear3 = nn.Linear(planes, planes * self.expansion, bias=False)
        self.bn3 = nn.BatchNorm1d(planes * self.expansion)
        self.relu = nn.ReLU(inplace=True)

    def forward(self, pxo_f):
        p, x, o, fpfh = pxo_f
        identity = x
        
        x = self.relu(self.bn1(self.linear1(x)))
        
        # 一次forward得到两个分支的输出
        x_trans, x_edge = self.fused_layer([p, x, o, fpfh])
        
        # 融合分支
        x = x_trans + x_edge
        
        x = self.bn3(self.linear3(x))
        x += identity
        x = self.relu(x)
        
        return [p, x, o, fpfh]

class PointTransformerSeg(nn.Module):
    def __init__(self, block, blocks, in_channels=6, num_classes=13):
        super().__init__()
        self.in_channels = in_channels
        self.in_planes, planes = in_channels, [32, 64, 128, 256, 512]
        fpn_planes, fpnhead_planes, share_planes = 128, 64, 8
        stride, nsample = [1, 4, 2, 2, 2], [8, 16, 16, 16, 16]
        self.enc1 = self._make_enc(
            block,
            planes[0],
            blocks[0],
            share_planes,
            stride=stride[0],
            nsample=nsample[0],
        )  # N/1
        self.enc2 = self._make_enc(
            block,
            planes[1],
            blocks[1],
            share_planes,
            stride=stride[1],
            nsample=nsample[1],
        )  # N/4
        self.enc3 = self._make_enc(
            block,
            planes[2],
            blocks[2],
            share_planes,
            stride=stride[2],
            nsample=nsample[2],
        )  # N/16
        self.enc4 = self._make_enc(
            block,
            planes[3],
            blocks[3],
            share_planes,
            stride=stride[3],
            nsample=nsample[3],
        )  # N/64
        self.enc5 = self._make_enc(
            block,
            planes[4],
            blocks[4],
            share_planes,
            stride=stride[4],
            nsample=nsample[4],
        )  # N/256
        self.dec5 = self._make_dec(
            block, planes[4], 1, share_planes, nsample=nsample[4], is_head=True
        )  # transform p5
        self.dec4 = self._make_dec(
            block, planes[3], 1, share_planes, nsample=nsample[3]
        )  # fusion p5 and p4
        self.dec3 = self._make_dec(
            block, planes[2], 1, share_planes, nsample=nsample[2]
        )  # fusion p4 and p3
        self.dec2 = self._make_dec(
            block, planes[1], 1, share_planes, nsample=nsample[1]
        )  # fusion p3 and p2
        self.dec1 = self._make_dec(
            block, planes[0], 1, share_planes, nsample=nsample[0]
        )  # fusion p2 and p1
        self.cls = nn.Sequential(
            nn.Linear(planes[0], planes[0]),
            nn.BatchNorm1d(planes[0]),
            nn.ReLU(inplace=True),
            nn.Linear(planes[0], num_classes),
        )

    def _make_enc(self, block, planes, blocks, share_planes=8, stride=1, nsample=16):
        layers = [
            TransitionDown(self.in_planes, planes * block.expansion, stride, nsample)
        ]
        self.in_planes = planes * block.expansion
        for _ in range(blocks):
            layers.append(
                block(self.in_planes, self.in_planes, share_planes, nsample=nsample)
            )
        return nn.Sequential(*layers)

    def _make_dec(
        self, block, planes, blocks, share_planes=8, nsample=16, is_head=False
    ):
        layers = [
            TransitionUp(self.in_planes, None if is_head else planes * block.expansion)
        ]
        self.in_planes = planes * block.expansion
        for _ in range(blocks):
            layers.append(
                block(self.in_planes, self.in_planes, share_planes, nsample=nsample)
            )
        return nn.Sequential(*layers)

    def forward(self, data_dict):
        p0 = data_dict["coord"]  # (n, 3)
        x0 = data_dict["feat"]  # (n, 39)
        o0 = data_dict["offset"].int()
        fpfh0 = x0[:, 6:39]      # (n, 33)，提取33维fpfh（从第6维开始，取33个维度）
        x0 = x0[:, :6]        # (n, 6)，保留xyz+rgb（前6维）
        #p0 = torch.cat([p0, fpfh0], dim=1)   # (n, 6)

        p1, x1, o1, fpfh1 = self.enc1([p0, x0, o0, fpfh0])
        p2, x2, o2, fpfh2 = self.enc2([p1, x1, o1, fpfh1])
        p3, x3, o3, fpfh3 = self.enc3([p2, x2, o2, fpfh2])
        p4, x4, o4, fpfh4 = self.enc4([p3, x3, o3, fpfh3])
        p5, x5, o5, fpfh5 = self.enc5([p4, x4, o4, fpfh4])
        x5 = self.dec5[1:]([p5, self.dec5[0]([p5, x5, o5, fpfh5]), o5, fpfh5])[1]
        x4 = self.dec4[1:]([p4, self.dec4[0]([p4, x4, o4, fpfh4], [p5, x5, o5, fpfh5]), o4, fpfh4])[1]
        x3 = self.dec3[1:]([p3, self.dec3[0]([p3, x3, o3, fpfh3], [p4, x4, o4, fpfh4]), o3, fpfh3])[1]
        x2 = self.dec2[1:]([p2, self.dec2[0]([p2, x2, o2, fpfh2], [p3, x3, o3, fpfh3]), o2, fpfh2])[1]
        x1 = self.dec1[1:]([p1, self.dec1[0]([p1, x1, o1, fpfh1], [p2, x2, o2, fpfh2]), o1, fpfh1])[1]
        x = self.cls(x1)
        return x


@MODELS.register_module("PointTransformer-Seg26")
class PointTransformerSeg26(PointTransformerSeg):
    def __init__(self, **kwargs):
        super(PointTransformerSeg26, self).__init__(
            Bottleneck, [1, 1, 1, 1, 1], **kwargs
        )


@MODELS.register_module("PointTransformer-Seg38")
class PointTransformerSeg38(PointTransformerSeg):
    def __init__(self, **kwargs):
        super(PointTransformerSeg38, self).__init__(
            Bottleneck, [1, 2, 2, 2, 2], **kwargs
        )


@MODELS.register_module("PointTransformer-Seg50")
class PointTransformerSeg50(PointTransformerSeg):
    def __init__(self, **kwargs):
        super(PointTransformerSeg50, self).__init__(
            Bottleneck, [1, 1, 1, 1, 1], **kwargs
        )
