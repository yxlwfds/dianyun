# 报错：`'Tensor' object is not callable`（推理阶段）排查

## 现象
在调用推理接口时出现异常：

- `TypeError: 'Tensor' object is not callable`
- 常见定位点：`det_model/mmdet3d/apis/inference.py` 中类似 `model.test_step(...)` 调用处

## 原因
该报错的本质是：

- 代码期望 `model.test_step` 是“可调用对象”（方法/函数）
- 但运行时 `model.test_step` 实际变成了一个 `torch.Tensor`（或其它不可调用对象）

这通常由以下情况导致：

- 模型实例上有同名属性 `test_step` 覆盖了类方法 `test_step`
- 外部代码/Hook/猴子补丁把 `model.test_step` 赋值成了张量或中间结果
- 不同版本的 mmengine/mmdet3d 对 Runner/Model 的 step 约定差异，导致对象结构不一致

## 处理
仓库内已对 `det_model/mmdet3d/apis/inference.py::inference_detector()` 做了兼容处理：

- 优先调用可调用的 `model.test_step`
- 若 `model.test_step` 不可调用（例如被 Tensor 覆盖），则回退到 `type(model).test_step(model, ...)`，绕过实例属性覆盖
- 若仍不可用，再尝试 `model.val_step`
- 最终仍失败会抛出包含类型信息的异常，便于定位覆盖来源

## 进一步定位建议
如果仍然报错，请重点确认：

- 是否有代码对 `model.test_step` / `model.val_step` 做了赋值
- 模型是否被某种包装器（DataParallel/DistributedDataParallel/自定义 wrapper）包裹，导致属性分发异常
- 当前运行环境中 mmengine/mmdet3d 的版本是否和该推理逻辑匹配
