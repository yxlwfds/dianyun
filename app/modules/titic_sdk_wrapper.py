from __future__ import annotations
import ctypes
import os
import threading
from enum import IntEnum
from typing import Optional, Tuple, Callable
import struct
import time
import numpy as np
from flatbuffers.table import Table
from app.core.types import PointCloudFrame

class ECallRetCode(IntEnum):
    RET_ERR_SUCCESS = 0
    RET_ERR_ERROR = -1001
    RET_ERR_INVALID_PARAMETER = -1002
    RET_ERR_BUFFER_TOO_SMALL = -1003
    RET_ERR_CLIENT_NOT_FOUND = -1004

class EPointCloudConfigOpt(IntEnum):
    NONE = 0
    UINT8_TO_REAL_DATA = 1 << 1
    GEN_MESH_FACE_INFO = (1 << 1) | (1 << 2)
    GEN_MESH_VERTEX_SET_INFO = (1 << 1) | (1 << 3)

class TiticFramePointCloud(ctypes.Structure):
    _fields_ = [
        ("frame_id_", ctypes.c_uint64),
        ("timestamp_", ctypes.c_uint64),
        ("rows_", ctypes.c_uint32),
        ("cols_", ctypes.c_uint32),
        ("resolution_x_", ctypes.c_double),
        ("resolution_y_", ctypes.c_double),
        ("sample_begin_x_", ctypes.c_double),
        ("sample_begin_y_", ctypes.c_double),
        ("offset_z_", ctypes.c_double),
        ("points_xyz_", ctypes.c_void_p),
        ("intensities_", ctypes.c_void_p),
    ]


def _fb_root_table(buf: bytes) -> Optional[Table]:
    if len(buf) < 8:
        return None
    root = struct.unpack_from("<I", buf, 0)[0]
    if root <= 0 or root >= len(buf):
        return None
    return Table(buf, root)


def _fb_field_vt_offset(field_index: int) -> int:
    # FlatBuffers field offsets in vtable are 2 bytes each, starting at vtable offset 4.
    # Generated code typically assigns VT_* constants as 4,6,8,... in declaration order.
    return 4 + 2 * field_index


def _fb_get_bool(t: Table, field_index: int, default: bool = False) -> bool:
    off = t.Offset(_fb_field_vt_offset(field_index))
    if off == 0:
        return default
    # bool stored as a byte
    return bool(struct.unpack_from("<?", t.Bytes, t.Pos + off)[0])


def _fb_get_u16(t: Table, field_index: int, default: int = 0) -> int:
    off = t.Offset(_fb_field_vt_offset(field_index))
    if off == 0:
        return default
    return int(struct.unpack_from("<H", t.Bytes, t.Pos + off)[0])


def _fb_get_u32(t: Table, field_index: int, default: int = 0) -> int:
    off = t.Offset(_fb_field_vt_offset(field_index))
    if off == 0:
        return default
    return int(struct.unpack_from("<I", t.Bytes, t.Pos + off)[0])


def _fb_get_u64(t: Table, field_index: int, default: int = 0) -> int:
    off = t.Offset(_fb_field_vt_offset(field_index))
    if off == 0:
        return default
    return int(struct.unpack_from("<Q", t.Bytes, t.Pos + off)[0])


def _fb_get_f64(t: Table, field_index: int, default: float = 0.0) -> float:
    off = t.Offset(_fb_field_vt_offset(field_index))
    if off == 0:
        return default
    return float(struct.unpack_from("<d", t.Bytes, t.Pos + off)[0])


def _fb_get_table_from_vector(t: Table, field_index: int, i: int) -> Optional[Table]:
    off = t.Offset(_fb_field_vt_offset(field_index))
    if off == 0:
        return None
    vec = t.Vector(off)
    n = t.VectorLen(off)
    if i < 0 or i >= n:
        return None
    # vector element is a uoffset_t to the table
    elem = vec + i * 4
    o = struct.unpack_from("<I", t.Bytes, elem)[0]
    if o <= 0:
        return None
    return Table(t.Bytes, elem + o)


def _fb_get_scalar_vector_bytes(t: Table, field_index: int) -> Optional[memoryview]:
    off = t.Offset(_fb_field_vt_offset(field_index))
    if off == 0:
        return None
    vec = t.Vector(off)
    n = t.VectorLen(off)
    # return raw bytes region as memoryview for numpy
    return memoryview(t.Bytes)[vec : vec + n]


def _fb_get_vector_len(t: Table, field_index: int) -> int:
    off = t.Offset(_fb_field_vt_offset(field_index))
    if off == 0:
        return 0
    return int(t.VectorLen(off))


def _fb_get_vector_ptr(t: Table, field_index: int) -> Optional[int]:
    off = t.Offset(_fb_field_vt_offset(field_index))
    if off == 0:
        return None
    return int(t.Vector(off))


def _fb_try_get_scalar(t: Table, field_index: int, getter: Callable[[Table, int, int], int]) -> Optional[int]:
    try:
        v = getter(t, field_index, 0)
        return int(v)
    except Exception:
        return None


def _fb_guess_dims_and_z(pc: Table) -> Optional[Tuple[int, int, int, str]]:
    candidates: list[Tuple[int, int, int, int]] = []
    for cols_idx in range(0, 24):
        for rows_idx in range(0, 24):
            if rows_idx == cols_idx:
                continue
            cols_u32 = _fb_try_get_scalar(pc, cols_idx, _fb_get_u32)
            rows_u32 = _fb_try_get_scalar(pc, rows_idx, _fb_get_u32)
            if cols_u32 and rows_u32:
                cols = int(cols_u32)
                rows = int(rows_u32)
                if 1 <= cols <= 20000 and 1 <= rows <= 20000:
                    total = cols * rows
                    if 1 <= total <= 5_000_000:
                        candidates.append((total, cols, rows, 1))

            cols_u16 = _fb_try_get_scalar(pc, cols_idx, _fb_get_u16)
            rows_u16 = _fb_try_get_scalar(pc, rows_idx, _fb_get_u16)
            if cols_u16 and rows_u16:
                cols = int(cols_u16)
                rows = int(rows_u16)
                if 1 <= cols <= 20000 and 1 <= rows <= 20000:
                    total = cols * rows
                    if 1 <= total <= 5_000_000:
                        candidates.append((total, cols, rows, 0))

    if not candidates:
        return None

    candidates.sort(key=lambda x: x[0], reverse=True)
    for total, cols, rows, _dtype_flag in candidates[:50]:
        for vec_idx in range(0, 32):
            try:
                ln = _fb_get_vector_len(pc, vec_idx)
            except Exception:
                continue
            if ln != total:
                continue

            ptr = _fb_get_vector_ptr(pc, vec_idx)
            if ptr is None:
                continue

            need_bytes = int(ln) * 8
            if ptr + need_bytes <= len(pc.Bytes):
                return cols, rows, vec_idx, "f64"

            need_bytes = int(ln) * 2
            if ptr + need_bytes <= len(pc.Bytes):
                return cols, rows, vec_idx, "i16"

    return None

class TiticSDKWrapper:
    _instance: Optional[TiticSDKWrapper] = None
    _lock = threading.Lock()
    _initialized: bool = False

    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(TiticSDKWrapper, cls).__new__(cls)
            return cls._instance

    def __init__(self, sdk_path: str):
        if hasattr(self, "_initialized") and self._initialized:
            return
        
        with self._lock:
            if hasattr(self, "_initialized") and self._initialized:
                return
            
            if not os.path.exists(sdk_path):
                raise FileNotFoundError(f"SDK DLL not found at: {sdk_path}")
            
            self.lib = ctypes.WinDLL(sdk_path)
            self._setup_functions()
            self.client_id = -1
            self._ip: Optional[str] = None
            self._control_port = 10061
            self._data_port = 10062
            self._notify_port = 10063
            self._initialized = True

    def _setup_functions(self):
        # int add_client(const char* ip_address, const EPointCloudConfigOpt pc_config, uint16_t control_port, uint16_t data_port, uint16_t notify_port);
        self.lib.add_client.argtypes = [
            ctypes.c_char_p, ctypes.c_int, ctypes.c_uint16, ctypes.c_uint16, ctypes.c_uint16
        ]
        self.lib.add_client.restype = ctypes.c_int

        # ECallRetCode wait_connected(int client_id, uint8_t seconds, uint8_t* connected)
        self.lib.wait_connected.argtypes = [
            ctypes.c_int, ctypes.c_uint8, ctypes.POINTER(ctypes.c_uint8)
        ]
        self.lib.wait_connected.restype = ctypes.c_int

        # ECallRetCode get_connect_state_by_id(int client_id, uint8_t* connected, uint64_t* state_code)
        self.lib.get_connect_state_by_id.argtypes = [
            ctypes.c_int, ctypes.POINTER(ctypes.c_uint8), ctypes.POINTER(ctypes.c_uint64)
        ]
        self.lib.get_connect_state_by_id.restype = ctypes.c_int

        # ECallRetCode start_scan_by_id(int client_id)
        self.lib.start_scan_by_id.argtypes = [ctypes.c_int]
        self.lib.start_scan_by_id.restype = ctypes.c_int

        # ECallRetCode stop_scan_by_id(int client_id)
        self.lib.stop_scan_by_id.argtypes = [ctypes.c_int]
        self.lib.stop_scan_by_id.restype = ctypes.c_int

        # ECallRetCode try_get_point_cloud_data_by_id(int client_id, int32_t usecs, char** buf, size_t* buf_size)
        self.lib.try_get_point_cloud_data_by_id.argtypes = [
            ctypes.c_int, ctypes.c_int32, ctypes.POINTER(ctypes.c_char_p), ctypes.POINTER(ctypes.c_size_t)
        ]
        self.lib.try_get_point_cloud_data_by_id.restype = ctypes.c_int

        # ECallRetCode free_data_memory(char* buf)
        self.lib.free_data_memory.argtypes = [ctypes.c_char_p]
        self.lib.free_data_memory.restype = ctypes.c_int

        # ECallRetCode clear_clients()
        self.lib.clear_clients.argtypes = []
        self.lib.clear_clients.restype = ctypes.c_int

    def connect(
        self,
        ip: str,
        *,
        control_port: int = 10061,
        data_port: int = 10062,
        notify_port: int = 10063,
    ) -> bool:
        self._ip = ip
        self._control_port = int(control_port)
        self._data_port = int(data_port)
        self._notify_port = int(notify_port)

        print(f"[TiticSDK] 正在尝试连接相机 IP: {ip} ...")

        # 1. Add Client
        # EPointCloudConfigOpt.UINT8_TO_REAL_DATA = 2
        client_id = self.lib.add_client(
            ip.encode(),
            int(EPointCloudConfigOpt.UINT8_TO_REAL_DATA),
            self._control_port,
            self._data_port,
            self._notify_port
        )

        if client_id <= 0:
            print(f"[TiticSDK] add_client 失败: 返回 ID 为 {client_id} (无效)")
            return False

        self.client_id = client_id
        print(f"[TiticSDK] add_client 成功: client_id={self.client_id}")

        # 2. Wait for Connection
        connected = ctypes.c_uint8(0)
        timeout_sec = 5
        print(f"[TiticSDK] 正在等待握手 (超时 {timeout_sec}s)...")
        ret = self.lib.wait_connected(self.client_id, timeout_sec, ctypes.byref(connected))
        
        try:
            ret_name = ECallRetCode(ret).name
        except ValueError:
            ret_name = f"UNKNOWN({ret})"
            
        print(f"[TiticSDK] WaitConnected 结果: {ret_name}, connected_val={connected.value}")

        # 3. Double check state code (与 C# 诊断逻辑一致)
        is_connected_final = ctypes.c_uint8(0)
        state_code = ctypes.c_uint64(0)
        self.lib.get_connect_state_by_id(self.client_id, ctypes.byref(is_connected_final), ctypes.byref(state_code))
        
        # state_code bits: Control(1), Data(2), Notify(4)
        print(f"[TiticSDK] 最终状态码: {state_code.value} (Control:{state_code.value&1}, Data:{(state_code.value&2)>>1}, Notify:{(state_code.value&4)>>2})")
        
        if is_connected_final.value == 1 and (state_code.value & 7) == 7:
            print(f"[TiticSDK] 相机连接完全正常: IP={ip}, ClientID={self.client_id}")
            return True

        print(f"[TiticSDK] 相机连接失败: IP={ip}, ClientID={self.client_id}")
        if (state_code.value & 1) == 0:
            print("[TiticSDK] 诊断: 控制通道 (10061) 失败。请检查 IP 和物理连接。")
        if (state_code.value & 2) == 0:
            print("[TiticSDK] 诊断: 数据通道 (10062) 失败。可能被其他软件占用或 UDP 被拦截。")
        return False

    def is_connected(self) -> bool:
        if self.client_id <= 0:
            return False
        
        is_connected_final = ctypes.c_uint8(0)
        state_code = ctypes.c_uint64(0)
        ret = self.lib.get_connect_state_by_id(self.client_id, ctypes.byref(is_connected_final), ctypes.byref(state_code))
        
        if ret != 0:
            return False
            
        # 与 C# 逻辑一致，必须满足三个通道全部开启 (1|2|4 = 7)
        return is_connected_final.value == 1 and (state_code.value & 7) == 7

    def start_capture(self) -> bool:
        if not self.is_connected():
            print(f"[TiticSDK] start_capture FAILED: client_id={self.client_id} is not fully connected")
            return False
            
        ret = int(self.lib.start_scan_by_id(self.client_id))
        if ret == 0:
            print(f"[TiticSDK] start_capture OK client_id={self.client_id}")
            return True
        print(f"[TiticSDK] start_capture FAILED client_id={self.client_id} ret={ret}")
        return False

    def disconnect(self) -> None:
        """显式断开连接并释放 SDK 资源"""
        if self.client_id != -1:
            print(f"[TiticSDK] 正在断开连接并释放资源 (ClientID={self.client_id})...")
            # 停止采集（以防还在运行）
            self.lib.stop_scan_by_id(self.client_id)
            # 清除所有客户端注册信息，彻底释放端口占用
            self.lib.clear_clients()
            self.client_id = -1
            print("[TiticSDK] 连接已安全结束。")

    def __del__(self):
        """析构时自动释放连接"""
        self.disconnect()

    def get_frame(self) -> Optional[PointCloudFrame]:
        if not self.is_connected():
            return None
        
        with self._lock:
            buf = ctypes.c_char_p()
            buf_size = ctypes.c_size_t()
            # try_get_point_cloud_data_by_id returns a buffer which is actually a pointer to a pointer of FramePointCloud
            # based on the C header and common SDK patterns
            ret = int(
                self.lib.try_get_point_cloud_data_by_id(
                    self.client_id, 100000, ctypes.byref(buf), ctypes.byref(buf_size)
                )
            )

            if ret == 0 and buf.value:
                raw: Optional[bytes] = None
                try:
                    # Copy bytes out of SDK-owned memory FIRST, then free.
                    raw = ctypes.string_at(buf, int(buf_size.value))
                finally:
                    try:
                        self.lib.free_data_memory(buf)
                    except Exception:
                        pass

                if not raw:
                    if not hasattr(self, "_dbg_last_log"):
                        self._dbg_last_log = 0.0
                    now = time.time()
                    if now - float(self._dbg_last_log) > 1.0:
                        self._dbg_last_log = now
                        print("[TiticSDK] get_frame: raw bytes empty after copy")
                    return None

                # Parse FlatBuffers root: FramePointClouds
                root = _fb_root_table(raw)
                if root is None:
                    if not hasattr(self, "_dbg_last_log"):
                        self._dbg_last_log = 0.0
                    now = time.time()
                    if now - float(self._dbg_last_log) > 1.0:
                        self._dbg_last_log = now
                        print(f"[TiticSDK] get_frame: FlatBuffers root invalid (raw_size={len(raw)})")
                    return None

                # FramePointClouds fields (inferred order):
                # 0: frames (vector<FramePointCloud>)
                pc = _fb_get_table_from_vector(root, field_index=0, i=0)
                if pc is None:
                    if not hasattr(self, "_dbg_last_log"):
                        self._dbg_last_log = 0.0
                    now = time.time()
                    if now - float(self._dbg_last_log) > 1.0:
                        self._dbg_last_log = now
                        print("[TiticSDK] get_frame: no frames[0] in payload")
                    return None

                # FramePointCloud fields inferred from Java class method order:
                # 0 frameId
                # 1 groupInfo
                # 2 uniformPointCloud
                # 3 cols
                # 4 rows
                # 5 resolutionX
                # 6 resolutionY
                # 7 resolutionZ
                # 8 sampleBeginX
                # 9 sampleBeginY
                # 10 sampleBeginZ
                # 11 sampleEndX
                # 12 sampleEndY
                # 13 sampleEndZ
                # 14 vertex16bit
                # 15 vertexReal
                # 16 uniformVertex16bit
                # 17 uniformVertexReal
                frame_id = _fb_get_u64(pc, 0, 0)
                guessed = _fb_guess_dims_and_z(pc)
                if guessed is None:
                    if not hasattr(self, "_dbg_last_log"):
                        self._dbg_last_log = 0.0
                    now = time.time()
                    if now - float(self._dbg_last_log) > 1.0:
                        self._dbg_last_log = now
                        print("[TiticSDK] get_frame: failed to infer rows/cols/z-vector mapping")
                    return None

                cols, rows, z_vec_idx, z_enc = guessed
                total = int(rows) * int(cols)

                res_x = _fb_get_f64(pc, 5, 0.0)
                res_y = _fb_get_f64(pc, 6, 0.0)
                res_z = _fb_get_f64(pc, 7, 0.0)
                begin_x = _fb_get_f64(pc, 8, 0.0)
                begin_y = _fb_get_f64(pc, 9, 0.0)
                begin_z = _fb_get_f64(pc, 10, 0.0)

                z_vals: Optional[np.ndarray] = None
                z_len = _fb_get_vector_len(pc, z_vec_idx)
                ptr = _fb_get_vector_ptr(pc, z_vec_idx)
                if ptr is None or z_len != total:
                    z_vals = None
                else:
                    if z_enc == "f64":
                        mv = memoryview(pc.Bytes)[ptr : ptr + z_len * 8]
                        z_vals = np.frombuffer(mv, dtype=np.float64, count=z_len)
                    else:
                        mv = memoryview(pc.Bytes)[ptr : ptr + z_len * 2]
                        z16 = np.frombuffer(mv, dtype=np.int16, count=z_len).astype(np.float64)
                        z_vals = z16 * float(res_z) + float(begin_z)

                if z_vals is None or int(z_vals.size) != total:
                    if not hasattr(self, "_dbg_last_log"):
                        self._dbg_last_log = 0.0
                    now = time.time()
                    if now - float(self._dbg_last_log) > 1.0:
                        self._dbg_last_log = now
                        zsz = -1 if z_vals is None else int(z_vals.size)
                        print(
                            f"[TiticSDK] get_frame: z length mismatch z={zsz} total={total} (rows={rows} cols={cols} z_vec_idx={z_vec_idx} z_enc={z_enc})"
                        )
                    return None

                # Build grid x/y and combine.
                # x changes along cols, y changes along rows.
                xs = (begin_x + np.arange(cols, dtype=np.float64) * res_x)
                ys = (begin_y + np.arange(rows, dtype=np.float64) * res_y)
                xx, yy = np.meshgrid(xs, ys)
                z_flat = z_vals.reshape(-1)
                points_xyz = np.stack([xx.reshape(-1), yy.reshape(-1), z_flat], axis=1)

                # Filter SDK sentinel/invalid Z values (often 1e9) and non-finite values.
                # Keep this conservative to avoid deleting real data.
                valid = np.isfinite(points_xyz).all(axis=1)
                if np.any(valid):
                    z = points_xyz[:, 2]
                    valid &= (np.abs(z) < 1e8)

                if not np.all(valid):
                    points_xyz = points_xyz[valid]

                points_xyz = points_xyz.astype(np.float32)

                if not hasattr(self, "_dbg_last_ok"):
                    self._dbg_last_ok = 0.0
                now = time.time()
                if now - float(self._dbg_last_ok) > 1.0:
                    self._dbg_last_ok = now
                    mn = np.nanmin(points_xyz, axis=0)
                    mx = np.nanmax(points_xyz, axis=0)
                    print(
                        f"[TiticSDK] get_frame OK: raw_size={len(raw)} rows={rows} cols={cols} points={points_xyz.shape[0]} "
                        f"range_x=({mn[0]:.3f},{mx[0]:.3f}) range_y=({mn[1]:.3f},{mx[1]:.3f}) range_z=({mn[2]:.3f},{mx[2]:.3f})"
                    )

                return PointCloudFrame(
                    points_xyz=points_xyz,
                    intensity=None,
                    timestamp_ms=None if frame_id == 0 else int(frame_id),
                )
            elif ret != 0:
                if not hasattr(self, "_last_get_frame_ret") or getattr(self, "_last_get_frame_ret") != ret:
                    self._last_get_frame_ret = ret
                    print(
                        f"[TiticSDK] get_frame FAILED ret={ret} client_id={self.client_id} ip={self._ip} ports=({self._control_port},{self._data_port},{self._notify_port})"
                    )
            elif not buf.value:
                if not hasattr(self, "_last_get_frame_empty"):
                    self._last_get_frame_empty = 0
                self._last_get_frame_empty += 1
                if not hasattr(self, "_last_get_frame_empty_log_ts"):
                    self._last_get_frame_empty_log_ts = 0.0
                now = time.time()
                if now - float(self._last_get_frame_empty_log_ts) > 5.0:
                    self._last_get_frame_empty_log_ts = now
                    print(
                        f"[TiticSDK] get_frame WARNING: empty buffer (ret=0) client_id={self.client_id} count={self._last_get_frame_empty}"
                    )

        return None
