from __future__ import annotations
import ctypes
import os
from typing import Optional
from app.core.types import PointCloudFrame

class TiticSDKWrapper:
    def __init__(self, sdk_path: str):
        if not os.path.exists(sdk_path):
            raise FileNotFoundError(f"SDK DLL not found at {sdk_path}")
        
        self.lib = ctypes.WinDLL(sdk_path)
        self._setup_functions()
        self.client_id = -1

    def _setup_functions(self):
        # ECallRetCode init_soft_control_and_data_rec_client(const char * ip_address, uint64_t point_cloud_opt, uint16_t control_port, uint16_t data_port, uint16_t notify_port, int* client_id)
        self.lib.init_soft_control_and_data_rec_client.argtypes = [
            ctypes.c_char_p, ctypes.c_uint64, ctypes.c_uint16, ctypes.c_uint16, ctypes.c_uint16, ctypes.POINTER(ctypes.c_int)
        ]
        self.lib.init_soft_control_and_data_rec_client.restype = ctypes.c_int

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

    def connect(self, ip: str) -> bool:
        client_id = ctypes.c_int(-1)
        # 1ull << 1 is UINT8_TO_REAL_DATA
        ret = self.lib.init_soft_control_and_data_rec_client(ip.encode(), 2, 10061, 10062, 10063, ctypes.byref(client_id))
        if ret == 0:
            self.client_id = client_id.value
            return True
        return False

    def start_capture(self) -> bool:
        if self.client_id == -1:
            return False
        return self.lib.start_scan_by_id(self.client_id) == 0

    def stop_capture(self) -> bool:
        if self.client_id == -1:
            return False
        return self.lib.stop_scan_by_id(self.client_id) == 0

    def get_frame(self) -> Optional[PointCloudFrame]:
        if self.client_id == -1:
            return None
        
        buf = ctypes.c_char_p()
        buf_size = ctypes.c_size_t()
        ret = self.lib.try_get_point_cloud_data_by_id(self.client_id, 100000, ctypes.byref(buf), ctypes.byref(buf_size))
        
        if ret == 0 and buf.value:
            # Note: This is a placeholder for actual parsing of the Titic FramePointCloud structure
            # In a real scenario, we would cast buf to FramePointCloud struct and extract data
            # For now, we simulate extraction or return mock if parsing is too complex without full headers
            self.lib.free_data_memory(buf)
            return None # Needs proper implementation based on FramePointCloud struct
        return None
