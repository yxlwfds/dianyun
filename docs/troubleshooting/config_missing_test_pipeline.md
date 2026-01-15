# 报错：`config missing test pipeline`（det_infer 推理阶段）排查

## 现象
在调用检测推理（例如远程 InferServer 的 det_infer）时出现异常：

- `AttributeError: config missing test pipeline: expected one of ...`
- 常见定位点：`det_model/mmdet3d/apis/inference.py` 的 `inference_detector()`

## 原因
`inference_detector()` 需要拿到一条“测试/验证数据处理流水线（pipeline）”，用于把输入点云封装成模型需要的格式。

但不同版本的 mmdet3d/mmengine 配置结构不一致，pipeline 可能出现在不同位置，例如：

- 新版（mmengine 风格）：
  - `cfg.test_dataloader.dataset.pipeline`
  - `cfg.val_dataloader.dataset.pipeline`
- 旧版（mmdet 风格）：
  - `cfg.data.test.pipeline`
  - `cfg.data.val.pipeline`
- 另外也可能放在：
  - `cfg.test_pipeline`
  - 更深层的 dataset 包装结构里（例如 `dataset=dict(dataset=..., pipeline=...)` / `ConcatDataset` / `RepeatDataset` 等）

当 `inference_detector()` 无法从配置中找到任何 `pipeline` 时，就会抛出该异常。

另外，在本仓库的 WSL InferServer 场景下，如果开启了 det 配置自动选配（`DIANYUN_DET_AUTO_SELECT=1`），
可能会选中“只有 `model=...`、但没有 `_base_ = ['rope_dataset.py']`”的配置文件（即 model-only 配置）。
此类配置本身不包含 `test_dataloader/val_dataloader/test_pipeline`，因此推理时会必然报该错误。

## 处理
### 1) 直接修复配置（推荐）
确保你的 config 中至少存在一处可用 pipeline（任选其一）：

- `test_dataloader.dataset.pipeline`
- `val_dataloader.dataset.pipeline`
- `data.test.pipeline`
- `data.val.pipeline`
- `test_pipeline`

如果你使用的是 WSL InferServer：

- 可以通过环境变量显式指定一个包含数据集/loader 配置的 det config（例如带 `_base_ = ['rope_dataset.py']` 的配置）：
  - `DIANYUN_DET_CONFIG=det_model/configs/rope/rope_det_model_a1.py`

### 2) 本仓库推理代码已增加兼容（无需改 config 也可跑）
仓库内已对 `det_model/mmdet3d/apis/inference.py::inference_detector()` 做了增强：

- 按既有逻辑优先读取：
  - `cfg.test_dataloader.dataset.pipeline` / `cfg.val_dataloader.dataset.pipeline`
  - `cfg.data.test.pipeline` / `cfg.data.val.pipeline`
  - `cfg.test_pipeline`
- 若仍找不到，则会在 `cfg` / `dataset_cfg` 中**递归搜索**第一个可用的 `pipeline`（兼容多层 dataset 包装/嵌套结构）

### 3) 传入 ndarray 点云时的注意事项
当你传入的不是点云文件路径（而是内存中的 `np.ndarray` / `torch.Tensor` 点云）时，推理代码会将 pipeline 首个加载算子调整为 `LoadPointsFromDict`。

如果你的 pipeline 的“第一个算子”并非加载点云的算子（例如前面还插了其它 transform），可能会导致后续数据键不匹配。

建议：

- 把“点云加载算子”放在 pipeline 的第一步
- 或确认 pipeline 前几步不会依赖 `lidar_points.lidar_path` 等文件路径字段

## 快速定位建议
- 检查实际加载的 config（尤其是远程服务端加载的那份）是否与本地一致
- 打印/查看：
  - `cfg.test_dataloader` / `cfg.val_dataloader` / `cfg.data` / `cfg.test_pipeline`
- 如果 config 来自第三方仓库/不同版本的 mmdet3d，优先对齐版本或补齐 pipeline 字段
