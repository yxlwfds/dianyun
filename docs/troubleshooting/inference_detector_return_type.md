# `inference_detector` 返回值变更（从二元组到单返回值）迁移说明

## 背景
项目内 `det_model/mmdet3d/apis/inference.py::inference_detector()` 的类型注解声明其返回值为：

- 单条推理：`Det3DDataSample`
- 批量推理：`SampleList`（等价于 `list[Det3DDataSample]`）

但此前实现中曾返回二元组：

- 单条：`(results[0], data[0])`
- 批量：`(results, data)`

这会导致静态类型检查报错（例如 pyright/mypy）：

- `Incompatible return value type (got "tuple[...]", expected "Det3DDataSample | list[Det3DDataSample]")`

同时也会让不同调用方对返回结构产生分歧。

## 变更内容
当前 `inference_detector()` **只返回推理结果**，不再返回预处理后的 `data`：

- 非 batch：返回 `results[0]`
- batch：返回 `results`

## 受影响的典型写法与迁移
### 旧写法（会在运行时报错：解包失败）
```python
det_res, _ = inference_detector(model, pcd)
```

### 新写法
```python
det_res = inference_detector(model, pcd)
```

如果你需要访问 pipeline 处理后的中间数据：
- 目前仓库内不再通过 `inference_detector` 的返回值暴露该数据
- 建议在调用侧自行构建/复用 pipeline 并在本地保留 `data`，或封装一个单独的辅助函数用于“返回 results + data”（不要复用 `inference_detector` 这个对外 API 名称）

## 快速自检
你可以全仓库搜索以下模式以定位需要迁移的调用点：

- `, _ = inference_detector(`

完成迁移后，应当不存在对 `inference_detector()` 返回值的二元组解包。
