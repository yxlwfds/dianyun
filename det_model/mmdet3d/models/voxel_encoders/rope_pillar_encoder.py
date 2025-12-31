from typing import Optional, Tuple

import torch
from mmcv.cnn import build_norm_layer
from mmcv.ops import DynamicScatter
from torch import Tensor, nn

from mmdet3d.registry import MODELS
from .utils import PFNLayer, get_paddings_indicator

@MODELS.register_module()
class ROPE_PillarFeatureNet(nn.Module):
    """Pillar Feature Net.

    The network prepares the pillar features and performs forward pass
    through PFNLayers.

    Args:
        in_channels (int, optional): Number of input features,
            either x, y, z or x, y, z, r. Defaults to 4.
        feat_channels (tuple, optional): Number of features in each of the
            N PFNLayers. Defaults to (64, ).
        with_distance (bool, optional): Whether to include Euclidean distance
            to points. Defaults to False.
        with_cluster_center (bool, optional): [description]. Defaults to True.
        with_voxel_center (bool, optional): [description]. Defaults to True.
        voxel_size (tuple[float], optional): Size of voxels, only utilize x
            and y size. Defaults to (0.2, 0.2, 4).
        point_cloud_range (tuple[float], optional): Point cloud range, only
            utilizes x and y min. Defaults to (0, -40, -3, 70.4, 40, 1).
        norm_cfg ([type], optional): [description].
            Defaults to dict(type='BN1d', eps=1e-3, momentum=0.01).
        mode (str, optional): The mode to gather point features. Options are
            'max' or 'avg'. Defaults to 'max'.
        legacy (bool, optional): Whether to use the new behavior or
            the original behavior. Defaults to True.
    """

    def __init__(self,
                 in_channels: Optional[int] = 4,
                 feat_channels: Optional[tuple] = (64, ),
                 with_distance: Optional[bool] = False,
                 with_cluster_center: Optional[bool] = True,
                 with_voxel_center: Optional[bool] = True,
                 voxel_size: Optional[Tuple[float]] = (0.2, 0.2, 4),
                 point_cloud_range: Optional[Tuple[float]] = (0, -40, -3, 70.4,
                                                              40, 1),
                 norm_cfg: Optional[dict] = dict(
                     type='BN1d', eps=1e-3, momentum=0.01),
                 mode: Optional[str] = 'max',
                 legacy: Optional[bool] = True):
        super(ROPE_PillarFeatureNet, self).__init__()
        assert len(feat_channels) > 0
        self.legacy = legacy
        # if with_cluster_center:
        #     in_channels += 3
        # if with_voxel_center:
        #     in_channels += 3
        # if with_distance:
        #     in_channels += 1
        self._with_distance = with_distance
        self._with_cluster_center = with_cluster_center
        self._with_voxel_center = with_voxel_center
        # Create PillarFeatureNet layers
        self.in_channels = in_channels
        feat_channels1 = [in_channels[0]] + list(feat_channels)
        feat_channels2 = [in_channels[1]] + list(feat_channels)
        pfn_layers1 = []
        pfn_layers2 = []
        for i in range(len(feat_channels1) - 1):
            in_filters = feat_channels1[i]
            out_filters = feat_channels1[i + 1]
            if i < len(feat_channels1) - 2:
                last_layer = False
            else:
                last_layer = True
            pfn_layers1.append(
                PFNLayer(
                    in_filters,
                    out_filters,
                    norm_cfg=norm_cfg,
                    last_layer=last_layer,
                    mode=mode))
        for i in range(len(feat_channels2) - 1):
            in_filters = feat_channels2[i]
            out_filters = feat_channels2[i + 1]
            if i < len(feat_channels2) - 2:
                last_layer = False
            else:
                last_layer = True
            pfn_layers2.append(
                PFNLayer(
                    in_filters,
                    out_filters,
                    norm_cfg=norm_cfg,
                    last_layer=last_layer,
                    mode=mode))
        self.pfn_layers1 = nn.ModuleList(pfn_layers1)
        self.pfn_layers2 = nn.ModuleList(pfn_layers2)

        # Need pillar (voxel) size and x/y offset in order to calculate offset
        self.vx = voxel_size[0]
        self.vy = voxel_size[1]
        self.vz = voxel_size[2]
        self.x_offset = self.vx / 2 + point_cloud_range[0]
        self.y_offset = self.vy / 2 + point_cloud_range[1]
        self.z_offset = self.vz / 2 + point_cloud_range[2]
        self.point_cloud_range = point_cloud_range

    def forward(self, features: Tensor, num_points: Tensor, coors: Tensor,
                *args, **kwargs) -> Tensor:
        """Forward function.

        Args:
            features (torch.Tensor): Point features or raw points in shape
                (N, M, C).
            num_points (torch.Tensor): Number of points in each pillar.
            coors (torch.Tensor): Coordinates of each voxel.

        Returns:
            torch.Tensor: Features of pillars.
        """
        
        features_ls1 = [features]
        
        features_ls2 = []   

        # 计算每个体素内的均值特征 (x_mean, y_mean, z_mean)
         # Create a mask for valid points
        valid_points_mask = (num_points > 0).unsqueeze(-1)  # Shape (N, 1)

        # Sum the coordinates of the valid points
        x_sum = torch.sum(features[:, :, 0] * valid_points_mask, dim=1)  # Sum of x for each pillar
        y_sum = torch.sum(features[:, :, 1] * valid_points_mask, dim=1)  # Sum of y for each pillar
        z_sum = torch.sum(features[:, :, 2] * valid_points_mask, dim=1)  # Sum of z for each pillar

        # Calculate the mean by dividing the sum by the number of valid points
        x_mean = x_sum / num_points.float()
        y_mean = y_sum / num_points.float()
        z_mean = z_sum / num_points.float()

        # Stack the mean values to create a feature vector for each pillar
        mean_coordinates = torch.stack([x_mean, y_mean, z_mean], dim=-1)  # Shape (N, 3)

        # Expand mean_coordinates to shape (N, M, 3) to match features' shape
        f_mean_coordinates = mean_coordinates.unsqueeze(1).expand(-1, features.shape[1], -1)
        features_ls1.append(f_mean_coordinates)

        # Find distance of x, y, and z from cluster center
        if self._with_cluster_center:
            points_mean = features[:, :, :3].sum(
                dim=1, keepdim=True) / num_points.type_as(features).view(
                    -1, 1, 1)
            f_cluster = features[:, :, :3] - points_mean
            features_ls2.append(f_cluster)

        # Find distance of x, y, and z from pillar center
        dtype = features.dtype
        if self._with_voxel_center:
            if not self.legacy:
                f_center = torch.zeros_like(features[:, :, :3])
                f_center[:, :, 0] = features[:, :, 0] - (
                    coors[:, 3].to(dtype).unsqueeze(1) * self.vx +
                    self.x_offset)
                f_center[:, :, 1] = features[:, :, 1] - (
                    coors[:, 2].to(dtype).unsqueeze(1) * self.vy +
                    self.y_offset)
                f_center[:, :, 2] = features[:, :, 2] - (
                    coors[:, 1].to(dtype).unsqueeze(1) * self.vz +
                    self.z_offset)
            else:
                f_center = features[:, :, :3]
                f_center[:, :, 0] = f_center[:, :, 0] - (
                    coors[:, 3].type_as(features).unsqueeze(1) * self.vx +
                    self.x_offset)
                f_center[:, :, 1] = f_center[:, :, 1] - (
                    coors[:, 2].type_as(features).unsqueeze(1) * self.vy +
                    self.y_offset)
                f_center[:, :, 2] = f_center[:, :, 2] - (
                    coors[:, 1].type_as(features).unsqueeze(1) * self.vz +
                    self.z_offset)
            features_ls2.append(f_center)

        if self._with_distance:
            points_dist = torch.norm(features[:, :, :3], 2, 2, keepdim=True)
            # features_ls.append(points_dist)

        # Combine together feature decorations
        feature1 = torch.cat(features_ls1, dim=-1)   # (bs, num_points, 6)
        feature2 = torch.cat(features_ls2, dim=-1) # (bs, num_points, 6)
        # The feature decorations were calculated without regard to whether
        # pillar was empty. Need to ensure that
        # empty pillars remain set to zeros.
        voxel_count = feature1.shape[1]
        mask1 = get_paddings_indicator(num_points, voxel_count, axis=0)
        mask1 = torch.unsqueeze(mask1, -1).type_as(feature1)
        feature1 *= mask1
        
        voxel_count = feature2.shape[1]
        mask2 = get_paddings_indicator(num_points, voxel_count, axis=0)
        mask2 = torch.unsqueeze(mask2, -1).type_as(feature2)
        feature2 *= mask2

        for pfn in self.pfn_layers1:
            feature1 = pfn(feature1, num_points)

        for pfn in self.pfn_layers2:
            feature2 = pfn(feature2, num_points)
        
        return feature1.squeeze(1), feature2.squeeze(1)