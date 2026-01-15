# 缺陷点数为 0（未查到缺陷点数）排查

## 现象
- 右侧统计显示：`总点数`正常（例如 48,492）
- `缺陷点数：0`
- 结果表格为空或仅显示“背景/缺陷”但缺陷占比为 0

## 结论（本项目当前实现的关键点）
- `缺陷点数`（页面切换到“缺陷分割/缺陷分析”，即 `module_index == 2`）来源于分割结果 `labels`：
  - 统计逻辑：`sum(labels > 0)`
- 当前 `SegmentationModule` 在分割模型未加载时，会使用 `DetectionResult.boxes`（检测框）把框内点标成缺陷。
  - 因此：**检测框为空（`boxes=[]`） => 分割 labels 全 0 => 缺陷点数必然为 0**

## 快速定位（看日志）
在系统日志中关注：
- `推理完成：检测到 X 个目标`
  - 如果 X 长期为 0：优先排查检测模块（模型未加载、阈值过滤、数据尺度不匹配等）
- 终端输出（控制台）会打印：
  - `Inference completed. points=..., defect_points=..., boxes=...`
  - 若 `defect_points > 0` 但 `boxes=0`：大概率是阈值 `min_confidence` 或 box 生成逻辑过严导致

另外一个非常常见的“看起来一直是 0”的原因是：
- UI 会校验 `labels.shape[0]` 必须等于当前展示点云的点数，否则会把 `labels` 置为 `None`（等同于“没有分割结果”）
- 这种情况下即使服务端/模型实际有输出，UI 仍会显示 `缺陷点数：0`

## 常见原因与处理
### 1) 检测模型未成功加载
可能原因：
- `torch` 不可用（Windows/环境缺失）
- 权重路径不存在：`DGT-wire-code/pretrained/model.partseg.t7`

处理建议：
- 确认权重文件存在
- 确认运行环境可 import `torch`
- 观察启动/推理阶段是否打印 `Successfully loaded DGT-wire-code model...`

### 2) 阈值过滤导致 boxes 为空
相关配置（`DetectionConfig`）：
- `min_defect_points`
- `min_confidence`

处理建议：
- 适当降低 `min_confidence`（例如 0.2 -> 0.1）
- 适当降低 `min_defect_points`
- 确认点云预处理后数据尺度与模型预期一致（过度归一化/尺度不一致会导致置信度异常）

### 3) 推理是远程模式，但远程服务返回空
`run_detection_and_segmentation` 会根据环境选择远程推理。

处理建议：
- 确认远程推理服务是否启动、地址是否正确
- 临时强制本地/远程的开关：检查环境变量 `DIANYUN_REMOTE_INFER`

另外一个非常常见的原因是：
- 远程推理使用队列协议（`DIANYUN_REMOTE_QUEUE_PROTO=1`）时，客户端会先 `enqueue` 再 `poll` 获取结果
- 如果客户端 `poll` 等待窗口过短（例如默认只等 `80ms`），而服务端一次推理需要 `6-8s`，客户端会误判“没有结果”并返回空：
  - `DetectionResult.boxes=[]`
  - `SegmentationResult.labels` 全 0
  - UI 就会显示 `缺陷数量：0` 或 `缺陷点数：0`

处理建议：
- 增大客户端等待超时（毫秒）：`DIANYUN_REMOTE_TIMEOUT_MS`
  - 建议设置为略大于服务端单帧推理耗时，例如：`12000` 或 `20000`
- 开启调试确认客户端是否真正拿到了结果：`DIANYUN_REMOTE_DEBUG=1`

补充：如果使用远程队列协议（`DIANYUN_REMOTE_QUEUE_PROTO=1`），当短时间 `poll` 仍为空时，客户端曾经会返回 `labels` 长度为 0，导致 UI 丢弃 labels。
- 已修复：客户端在 `poll` 为空时会返回与输入点数等长的全 0 labels，避免 UI 因 shape 不一致而丢弃。
- 若你希望观察真实的 labels 输出情况，可开启 `DIANYUN_REMOTE_DEBUG=1` 查看 `labels_nonzero`。

### 4) 远程 det_infer 报错：`ConfigDict` 没有 `test_dataloader`
典型日志：

`det_infer exception: 'ConfigDict' object has no attribute 'test_dataloader'`

原因：
- `mmdet3d/apis/inference.py` 的推理逻辑按 **新版 mmengine 配置结构**（`cfg.test_dataloader.dataset.pipeline`）取 pipeline
- 但当前加载的配置文件是 **旧版结构**（常见是 `cfg.data.test.pipeline` 或 `cfg.test_pipeline`）

处理：
- 已在仓库内对 `det_model/mmdet3d/apis/inference.py::inference_detector()` 增加兼容：
  - 若 `cfg.test_dataloader` 不存在，则回退读取 `cfg.data.test.pipeline` 或 `cfg.test_pipeline`
  - 并在传入点云 ndarray 时，将 pipeline 的首个加载算子调整为 `LoadPointsFromDict`
- 更新远程推理后应不再抛该异常；否则请检查配置文件是否确实包含 `pipeline`（至少能找到一条测试 pipeline）

## 代码定位
- UI 统计：`app/ui/main_window.py`：
  - `module_index == 2` 时统计 `labels > 0` 为“缺陷点数”
- 推理与回传：`app/ui/controllers/stream_controller.py`
  - 推理完成日志：`推理完成：检测到 {len(det.boxes)} 个目标`
- 检测：`app/modules/detection.py`
- 分割（无 seg 模型时依赖检测框）：`app/modules/segmentation.py`
