from typing import List

import torch
from torch import Tensor, nn

from mmdet3d.registry import MODELS


@MODELS.register_module()
class ROPE_PointPillarsScatter(nn.Module):
    """Point Pillar's Scatter.

    Converts learned features from dense tensor to sparse pseudo image.

    Args:
        in_channels (int): Channels of input features.
        output_shape (list[int]): Required output shape of features.
    """

    def __init__(self, in_channels: int, output_shape: List[int]):
        super().__init__()
        self.output_shape = output_shape
        self.ny = output_shape[0]
        self.nx = output_shape[1]
        self.in_channels = in_channels

    def forward(self,
                voxel_features: Tensor,                
                coors: Tensor,
                batch_size: int = None) -> Tensor:
        """Foraward function to scatter features."""
        # TODO: rewrite the function in a batch manner
        # no need to deal with different batch cases
        voxel_features_1 = voxel_features[0]
        voxel_features_2 = voxel_features[1]
        if batch_size is not None:
            return self.forward_batch(voxel_features_1, voxel_features_2, coors, batch_size)
        else:
            return self.forward_single(voxel_features_1, voxel_features_2, coors)

    def forward_single(self, voxel_features_1: Tensor, voxel_features_2: Tensor, coors: Tensor) -> Tensor:
        """Scatter features of single sample.

        Args:
            voxel_features (torch.Tensor): Voxel features in shape (N, M, C).
            coors (torch.Tensor): Coordinates of each voxel.
                The first column indicates the sample ID.
        """
        # Create the canvas for this sample
        canvas1 = torch.zeros(
            self.in_channels,
            self.nx * self.ny,
            dtype=voxel_features_1.dtype,
            device=voxel_features_1.device)

        indices = coors[:, 2] * self.nx + coors[:, 3]
        indices = indices.long()
        voxels1 = voxel_features_1.t()
        canvas1[:, indices] = voxels1
        canvas1 = canvas1.view(1, self.in_channels, self.ny, self.nx)

        canvas2 = torch.zeros(
                self.in_channels,
                self.nx * self.ny,
                dtype=voxel_features_2.dtype,
                device=voxel_features_2.device)
        voxels2 = voxel_features_2.t()
        canvas2[:, indices] = voxels2
        canvas2 = canvas2.view(1, self.in_channels2, self.ny, self.nx)

        return canvas1, canvas2

    def forward_batch(self, voxel_features_1: Tensor, voxel_features_2: Tensor, coors: Tensor,
                      batch_size: int) -> Tensor:
        """Scatter features of single sample.

        Args:
            voxel_features (torch.Tensor): Voxel features in shape (N, M, C).
            coors (torch.Tensor): Coordinates of each voxel in shape (N, 4).
                The first column indicates the sample ID.
            batch_size (int): Number of samples in the current batch.
        """
        # batch_canvas will be the final output.
        batch_canvas1 = []
        batch_canvas2 = []
        for batch_itt in range(batch_size):
            # Create the canvas for this sample
            canvas1 = torch.zeros(
                self.in_channels,
                self.nx * self.ny,
                dtype=voxel_features_1.dtype,
                device=voxel_features_1.device)

            # Only include non-empty pillars
            batch_mask = coors[:, 0] == batch_itt
            this_coors = coors[batch_mask, :]
            indices = this_coors[:, 2] * self.nx + this_coors[:, 3]
            indices = indices.type(torch.long)
            voxels1 = voxel_features_1[batch_mask, :]
            voxels1 = voxels1.t()

            # Now scatter the blob back to the canvas.
            canvas1[:, indices] = voxels1

            # Append to a list for later stacking.
            batch_canvas1.append(canvas1)

            canvas2 = torch.zeros(
                    self.in_channels,
                    self.nx * self.ny,
                    dtype=voxel_features_2.dtype,
                    device=voxel_features_2.device)
            voxels2 = voxel_features_2[batch_mask, :].t()
            canvas2[:, indices] = voxels2
            batch_canvas2.append(canvas2)
        # Stack to 3-dim tensor (batch-size, in_channels, nrows*ncols)
        batch_canvas1 = torch.stack(batch_canvas1, 0)
        batch_canvas2 = torch.stack(batch_canvas2, 0)
        # Undo the column stacking to final 4-dim tensor
        batch_canvas1 = batch_canvas1.view(batch_size, self.in_channels, self.ny,
                                         self.nx)
        batch_canvas2 = batch_canvas2.view(batch_size, self.in_channels, self.ny,
                                         self.nx)

        return batch_canvas1, batch_canvas2
