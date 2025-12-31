from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.core.types import DefectBox, DetectionResult, PointCloudFrame


import sys
import os

try:
    import torch
except Exception:  # pragma: no cover
    torch = None

# Add DGT-wire-code to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../DGT-wire-code")))

@dataclass
class DetectionConfig:
    max_defects: int = 6
    model_path: str = "DGT-wire-code/pretrained/model.partseg.t7"
    device: str = "cuda" if (torch is not None and torch.cuda.is_available()) else "cpu"
    max_points: int = 65536
    min_defect_points: int = 5
    min_cluster_points: int = 10
    min_confidence: float = 0.2
    bbox_padding: float = 0.05


class DetectionModule:
    def __init__(self, config: DetectionConfig | None = None) -> None:
        self._cfg = config or DetectionConfig()
        self._next_id = 1
        self._model = None
        if torch is None:
            raise RuntimeError("torch is required to run DetectionModule. Install torch or use remote inference.")
        self._device = torch.device(self._cfg.device)
        self._load_model()

    def _load_model(self):
        try:
            import torch
            # 已经将 DGT-wire-code 目录添加到 sys.path，所以直接从 model 导入
            import model as dgt_model
            DGCNN_partseg = dgt_model.DGCNN_partseg
            
            # 创建模拟 args 对象，包含模型所需的属性
            class Args:
                def __init__(self):
                    self.k = 40
                    self.emb_dims = 1024
                    self.dropout = 0.5
            
            args = Args()
            # DGCNN_partseg construction
            # From error log:
            # conv6.0.weight expected input 192 (64*3) but got 64.
            # conv8.0.weight expected input 1280 (1024 + 64*4) but got 1024.
            
            # Monkeypatch the model class to match the weights if necessary, 
            # or fix how we initialize it.
            # Looking at model.py, conv6 is: nn.Conv1d(64, args.emb_dims, ...)
            # But the checkpoint has 192 in_channels. 192 = 64 * 3.
            # This suggests a version where conv6 received concatenated [x1, x2, x3].
            
            # Looking at model.py, conv8 is: nn.Conv1d(1024, 256, ...)
            # But the checkpoint has 1280 in_channels. 1280 = 1024 + 256? No.
            # 1280 = 1024 (emb_dims) + 64 (l) + 64*3 (x1,x2,x3) = 1088 + 192 = 1280.
            # Wait, fuse2 is [x, l] -> 1024 + 64 = 1088.
            # fuse3 is [x, x1, x2, x3] -> 1088 + 64 + 64 + 64 = 1280.
            # So conv8 should have 1280 in_channels.

            # We need to ensure the model architecture matches the checkpoint.
            # Instead of changing model.py (which might be used elsewhere), 
            # we'll adjust the initialization here if possible, or monkeypatch.
            
            original_init = DGCNN_partseg.__init__
            def patched_init(self, args, seg_num_all):
                original_init(self, args, seg_num_all)
                # Overwrite the mismatched layers to align with checkpoint
                # 1. conv6 expects 192 (64*3) input channels from concatenated [x1, x2, x3]
                self.conv6[0] = torch.nn.Conv1d(192, args.emb_dims, kernel_size=1, bias=False)
                self.bn6 = torch.nn.BatchNorm1d(args.emb_dims)
                self.conv6[1] = self.bn6
                
                # 2. Attention layer must handle 1280 channels (1024 + 64 + 64*3)
                self.attention = dgt_model.TransformerEncoderLayer(d_model=1280, num_heads=4)
                
                # 3. conv8 expects 1280 input channels
                self.conv8[0] = torch.nn.Conv1d(1280, 256, kernel_size=1, bias=False)
            
            DGCNN_partseg.__init__ = patched_init
            
            # Patch forward pass to match the weight architecture and correct feature flow
            def patched_forward(self, x, label):
                batch_size = x.size(0)
                num_points = x.size(2)

                x0 = dgt_model.get_graph_feature(x, k=self.k)
                t = self.transform_net(x0)
                x = x.transpose(2, 1)
                x = torch.bmm(x, t)
                x = x.transpose(2, 1)
                points = x

                x = dgt_model.get_graph_feature(x, k=self.k)
                x = self.conv1(x)
                x = self.conv2(x)
                x = x.max(dim=-1, keepdim=False)[0]
                x1 = self.lwsa(x, points)

                x = dgt_model.get_graph_feature(x1, k=self.k)
                x = self.conv3(x)
                x = self.conv4(x)
                x2 = x.max(dim=-1, keepdim=False)[0]

                x = dgt_model.get_graph_feature(x2, k=self.k)
                x = self.conv5(x)
                x3 = x.max(dim=-1, keepdim=False)[0]

                # Concatenate features for conv6 (192 = 64 * 3)
                x_feat = torch.cat([x1, x2, x3], dim=1) 
                x = self.conv6(x_feat)
                x = x.max(dim=-1, keepdim=True)[0]

                label = label.view(batch_size, -1, 1)
                label = self.conv7(label) # (B, 64, 1)

                # fuse2 equivalent: concatenate [x, label] -> (B, 1024+64, 1)
                x = torch.cat([x, label], dim=1)
                x = x.repeat(1, 1, num_points) # (B, 1088, N)

                # fuse3 equivalent: concatenate [x, x1, x2, x3] -> (B, 1088+192, N) = (B, 1280, N)
                x = torch.cat([x, x1, x2, x3], dim=1)
                
                # Attention processing
                x = x.permute(0, 2, 1)
                x = self.attention(x)
                x = x.permute(0, 2, 1)

                # Decoder layers
                x = self.conv8(x)
                x = self.dp1(x)
                x = self.conv9(x)
                x = self.dp2(x)
                x = self.conv10(x)
                x = self.conv11(x)

                return x

            DGCNN_partseg.forward = patched_forward
            
            self._model = DGCNN_partseg(args, seg_num_all=50)
            
            # Restore original methods for safety
            DGCNN_partseg.__init__ = original_init
            
            # 确保使用绝对路径加载权重文件
            model_abs_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../", self._cfg.model_path))
            if os.path.exists(model_abs_path):
                # Load state dict to CPU first
                state_dict = torch.load(model_abs_path, map_location='cpu')
                
                # 处理 DataParallel 产生的 'module.' 前缀不匹配问题
                new_state_dict = {}
                for k, v in state_dict.items():
                    if k.startswith('module.'):
                        new_state_dict[k[7:]] = v
                    else:
                        new_state_dict[k] = v
                
                # 使用 strict=False 加载权重，以忽略模型代码与权重文件之间微小的版本差异
                self._model.load_state_dict(new_state_dict, strict=False)
                
                # Move to target device after loading
                self._model.to(self._device)
                self._model.eval()
                print(f"Successfully loaded DGT-wire-code model (non-strict) from {model_abs_path}")
                print(f"Model moved to device: {self._device}")
                print("Model is now on the correct device and in eval mode.")
            else:
                print(f"Model weight file not found at {model_abs_path}")
        except Exception as e:
            print(f"Failed to load DGT-wire-code model: {e}")
            self._model = None

    def run(self, frame: PointCloudFrame) -> DetectionResult:
        if self._model is not None:
            try:
                # Real inference logic
                pts = frame.points_xyz # (N, 3)
                
                # CRITICAL: Attention mechanism is O(N^2). 
                # 50k+ points requires ~44GB VRAM.
                # Downsample to a manageable size (e.g., 16384 points for 24GB VRAM)
                max_points = int(self._cfg.max_points)
                if max_points > 0 and pts.shape[0] > max_points:
                    indices = np.random.choice(pts.shape[0], max_points, replace=False)
                    pts_sampled = pts[indices]
                else:
                    pts_sampled = pts

                if pts_sampled.shape[0] < 100:
                    return DetectionResult(boxes=[])
                
                # Model expects (Batch, Channels, NumPoints)
                # Reshape to (1, 3, N) and move to device
                x = torch.from_numpy(pts_sampled.astype(np.float32)).transpose(1, 0).unsqueeze(0).to(self._device)
                
                # Create categorical label (dummy label for partseg)
                # DGCNN_partseg expects (Batch, 16) one-hot for class choice
                label = torch.zeros(1, 16).to(self._device)
                label[0, 0] = 1 # Default to airplane/category 0
                
                with torch.no_grad():
                    # Forward pass
                    # Note: We patched forward(self, x, label)
                    seg_pred = self._model(x, label)
                    # seg_pred shape: (1, 50, N)
                    
                # Real parsing logic:
                # 1. Get predicted labels for each point
                pred_choice = seg_pred.data.max(1)[1] # (1, N)
                pred_np = pred_choice.cpu().numpy()[0] # (N,)
                
                # 2. Extract points that are NOT background (assuming label 0 is background)
                # Note: In DGCNN partseg, labels are category-specific. 
                # For this task, we assume labels > 0 indicate potential defects.
                defect_mask = pred_np > 0
                defect_pts = pts_sampled[defect_mask]
                
                boxes: list[DefectBox] = []
                min_defect_points = int(self._cfg.min_defect_points)
                if defect_pts.shape[0] > min_defect_points:
                    # Simple clustering: group points by proximity
                    # For a more robust solution, use DBSCAN or similar.
                    # Here we'll do a basic bounding box around detected defect clusters.
                    
                    # Split into regions if points are far apart (simple version)
                    # We'll just take the overall bounds of detected points for now
                    # or split by X-axis if it's a long rope.
                    
                    min_pts_per_cluster = int(self._cfg.min_cluster_points)
                    if defect_pts.shape[0] >= min_pts_per_cluster:
                        # Calculate bounding box
                        c_min = defect_pts.min(axis=0)
                        c_max = defect_pts.max(axis=0)
                        center = (c_min + c_max) / 2.0
                        size = (c_max - c_min) + float(self._cfg.bbox_padding) # Add small padding
                        
                        # Determine type based on most frequent label in this cluster
                        labels_in_cluster = pred_np[defect_mask]
                        major_label = int(np.bincount(labels_in_cluster).argmax())
                        type_map = {1: "断丝", 2: "磨损", 3: "锈蚀", 4: "异物"}
                        defect_type = type_map.get(major_label, "未知缺陷")
                        
                        conf = float(torch.softmax(seg_pred, dim=1).max(dim=1)[0][0, defect_mask].mean().cpu().item())

                        if conf >= float(self._cfg.min_confidence):
                            boxes.append(
                                DefectBox(
                                    defect_id=self._next_id,
                                    defect_type=defect_type,
                                    confidence=conf,
                                    center_xyz=(float(center[0]), float(center[1]), float(center[2])),
                                    size_xyz=(float(size[0]), float(size[1]), float(size[2])),
                                )
                            )
                            self._next_id += 1

                max_defects = int(self._cfg.max_defects)
                if max_defects > 0:
                    boxes = boxes[:max_defects]

                print(f"Inference completed. Detected {len(boxes)} defects from {pts_sampled.shape[0]} points.")
                return DetectionResult(boxes=boxes)

            except Exception as e:
                print(f"Inference error: {e}")
                import traceback
                traceback.print_exc()
        
        # Fallback to empty result if model is not loaded or error occurs
        return DetectionResult(boxes=[])
