# 点云缺陷检测与分割系统（实验室版 UI）

## 运行环境

- Python 3.10+（建议）
- Windows
- PyQt5

## 安装与运行

### 使用 uv（推荐）

```bash
uv sync
uv run python main.py
```

### 使用 pip（兼容）

```bash
pip install -r requirements.txt
python main.py
```

## 功能模块（模块化解耦）

系统按 5 大模块解耦，通过标准化输入输出数据结构串联。

- 数据采集模块：`app/modules/acquisition.py`
- 预处理模块：`app/modules/preprocessing.py`
- 缺陷检测模块：`app/modules/detection.py`
- 缺陷分割模块：`app/modules/segmentation.py`
- 可视化模块：`app/ui/pointcloud_view.py` + `app/ui/main_window.py`

流水线编排：`app/core/pipeline.py`

## 数据结构与接口

- 点云帧：`app/core/types.py::PointCloudFrame`
- 检测结果：`app/core/types.py::DetectionResult` / `DefectBox`
- 分割结果：`app/core/types.py::SegmentationResult`

统一调用方式：

- 采集：`AcquisitionModule.get_frame() -> PointCloudFrame`
- 预处理：`PreprocessModule.run(frame) -> PointCloudFrame`
- 检测：`DetectionModule.run(frame) -> DetectionResult`
- 分割：`SegmentationModule.run(frame, detection) -> SegmentationResult`

## 真实相机 / 真实算法如何接入

### 1) 接入 3D 激光相机（替换采集模块）

修改文件：`app/modules/acquisition.py`

- 将 `get_frame()` 内部的“点云生成逻辑”替换为相机 SDK 取帧。
- 返回值保持为 `PointCloudFrame(points_xyz, intensity, timestamp_ms)`。
- 建议：在模块内部维护连接句柄/状态（连接、断开、异常重连），UI 只调用标准接口。

### 2) 接入预处理算法

修改文件：`app/modules/preprocessing.py`

- 替换 `run()` 内部逻辑为真实的去噪、降采样、归一化。
- 输入输出仍保持 `PointCloudFrame`。

### 3) 接入缺陷检测与分割模型

修改文件：

- 检测：`app/modules/detection.py`
- 分割：`app/modules/segmentation.py`

要求：

- 检测输出 `DetectionResult(boxes=[DefectBox(...), ...])`
- 分割输出 `SegmentationResult(labels, classes)`
- `labels` 为与点云点数等长的 `int32` 数组（每个点的类别 id）

## UI 说明

入口：`main.py`

界面三栏：

- 左侧：采集连接、开始/停止采集、预处理参数（降采样/去噪）
- 中间：点云可视化（缺陷点标红、缺陷框标黄）
- 右侧：缺陷列表、指标、系统日志

## 常见问题

- 若出现 OpenGL 相关报错：通常是显卡驱动/远程桌面环境导致。可以先确认本机显卡驱动正常；如需降级到 2D 展示方案，可继续提需求，我可以提供不依赖 OpenGL 的可视化版本。
