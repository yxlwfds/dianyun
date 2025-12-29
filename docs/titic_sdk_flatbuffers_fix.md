# Titic SDK 点云闪退根因与修复方案（FlatBuffers 解析）

## 背景
当前 `app/modules/titic_sdk_wrapper.py` 使用 `try_get_point_cloud_data_by_id(int client_id, int32_t usecs, char** buf, size_t* buf_size)` 从 Titic SDK 获取点云。

现状中曾将 `buf` 强行 `ctypes.cast` 为自定义的 `TiticFramePointCloud`，并进一步尝试从其字段 `points_xyz_` 读取点云数据，导致 **进程直接退出**（无 Python traceback）。

## 问题现象
日志稳定复现：

- 能打印出 `Frame header: rows=4, cols=1 ...`
- 随后在 `Converting points_xyz_ to numpy...` 或 `from_address(...)` 时崩溃退出
- 还能观察到类似 `points_xyz_ pointer value: 11258999068426240` 这种明显异常的“指针值”

## 根因分析
### 1. 崩溃类型：Access Violation
该退出属于 **C/C++ 层非法内存访问（Access Violation）**：

- numpy/ctypes 一旦尝试从错误地址读取内存
- 操作系统直接杀掉进程
- 因此不会抛出 Python Exception，也不会有 traceback

### 2. 解析协议错误：`buf` 不是“结构体指针”
从 SDK 头文件与官方示例可确认：

- C API 返回类型为 `char** buf` + `size_t* buf_size`，并要求调用 `free_data_memory(buf)` 释放。
- C++ 的真实点云结构 `titic::FramePointCloud`（`CommonTypeDef.hpp`）包含大量 `std::vector<>` 字段，不可能通过一个简单的 C struct 指针跨语言直接暴露。
- C# 官方示例 `frame_recive.cs` 将返回数据解析为 `titic.fb.FramePointClouds` 并检查 `ByteBuffer != null`。
- `profilometer_sdk.jar` 中存在 `titic/fb/FramePointClouds.class` 等类，且其方法名符合 FlatBuffers Java 生成代码风格（如 `getRootAsFramePointClouds`, `framesLength`, `uniformVertexRealAsByteBuffer` 等）。

结论：

> `try_get_point_cloud_data_by_id` 返回的 `buf` 是 **FlatBuffers 序列化后的字节流**（FramePointClouds），而不是 `FramePointCloud` 的内存结构体，更不存在可直接解引用的 `points_xyz_` 指针。

因此，当前将 `buf` cast 为结构体并读取“指针字段”的做法必然产生垃圾地址，并触发崩溃。

## 修复目标
- **不再**对 `buf` 做任何 `ctypes.Structure` 的 cast
- 只把 `buf` 当作 `buf_size` 指定长度的字节流
- 将字节流解析为 FlatBuffers 的 `FramePointClouds` / `FramePointCloud`
- 从解析结果中获取 `rows/cols/resolution/sampleBegin` 等字段，并从 `uniformVertexReal` 或 `uniformVertex16bit` 重建点云 `points_xyz`
- 完整流程中确保：
  - 先复制 bytes
  - 再调用 `free_data_memory(buf)`
  - Python 侧只操作自己持有的 bytes / numpy 数组

## 实施方案（代码变更）
### 1. 新增依赖
在 Python 端解析 FlatBuffers 需要依赖：

- `flatbuffers`（Python runtime）

计划：
- 在 `requirements.txt` 增加 `flatbuffers`（版本可先不锁死，或后续根据环境统一锁定）

### 2. 生成 / 引入 FlatBuffers Python 解析代码
有两种路线：

- **路线 A（推荐）**：拿到 `.fbs` schema，使用 `flatc --python` 生成 `titic/fb/*.py`，并加入项目。
- **路线 B（备用）**：如果拿不到 `.fbs`，则从 Java `.class` / C# 生成代码反推 schema 或字段编号，手写最小解析（成本更高，不推荐）。

当前仓库里没有 `.fbs`，但已确认 jar 里有 Java 生成类；后续优先从 SDK 发行包、C# 依赖或 vendor 处获取 `.fbs`。

### 3. 修改 `get_frame()`
修改点：

- 调用 `try_get_point_cloud_data_by_id` 后：
  - 若 `ret != 0`：按错误处理返回 `None`
  - 若 `ret == 0` 且 `buf` 非空：
    - 复制 bytes：`ctypes.string_at(buf, buf_size.value)`
    - 释放 SDK 内存：`free_data_memory(buf)`
    - FlatBuffers 解析：`FramePointClouds.GetRootAsFramePointClouds(buf_bytes, 0)`
    - 提取第一帧（或按策略挑选最新帧）
    - 优先使用 `uniformVertexReal`：
      - 如果 `uniformVertexRealLength > 0`：直接读取 z 数组
      - 否则使用 `uniformVertex16bit` 并按 `resolution_z` / `trans_z` 转换（参照 C++ 示例逻辑）
    - 用 `rows/cols/sampleBeginX/sampleBeginY/resolutionX/resolutionY` 重建 x,y

### 4. 删除/回滚临时调试日志
在确认稳定后再移除当前加入的大量 debug print。

## 兼容性/风险
- FlatBuffers 解析必须和 SDK 返回格式一致；如果 SDK 返回的根对象不是 `FramePointClouds`，需按真实 root 调整。
- 目前现场显示 `rows=4 cols=1`，数据量异常小，可能与相机模式/作业配置有关，但不影响解析正确性。

## 验收标准
- 手动扫描后程序不再闪退
- `get_frame()` 能稳定返回 `PointCloudFrame(points_xyz, intensity, timestamp_ms)` 或在无数据时返回 `None`
- UI 能持续运行并渲染点云（即使点数少）

