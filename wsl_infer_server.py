from __future__ import annotations

import os
import threading
import time
from collections import deque
from typing import Any, Deque, Dict, Optional, Tuple

import numpy as np
import zmq

from app.core.types import DefectBox, DetectionResult, PointCloudFrame, SegmentationResult

import sys


def _cfg_has_test_pipeline(cfg: Any) -> bool:
    # We consider it valid if inference_detector() can find any of these.
    try:
        td = getattr(cfg, "test_dataloader", None)
        if td is not None and getattr(td, "dataset", None) is not None:
            ds = getattr(td, "dataset", None)
            if getattr(ds, "pipeline", None) is not None:
                return True
    except Exception:
        pass
    try:
        vd = getattr(cfg, "val_dataloader", None)
        if vd is not None and getattr(vd, "dataset", None) is not None:
            ds = getattr(vd, "dataset", None)
            if getattr(ds, "pipeline", None) is not None:
                return True
    except Exception:
        pass

    try:
        data = getattr(cfg, "data", None)
        if data is not None:
            test_cfg = getattr(data, "test", None)
            if test_cfg is not None and getattr(test_cfg, "pipeline", None) is not None:
                return True
            val_cfg = getattr(data, "val", None)
            if val_cfg is not None and getattr(val_cfg, "pipeline", None) is not None:
                return True
    except Exception:
        pass

    try:
        if getattr(cfg, "test_pipeline", None) is not None:
            return True
    except Exception:
        pass
    return False


_DET: Optional[object] = None
_DET_LOCK = threading.Lock()

_SEG: Optional[object] = None
_SEG_LOCK = threading.Lock()


_REQ_LOCK = threading.Lock()
_REQ_CV = threading.Condition(_REQ_LOCK)
_REQ_Q: Deque[_InferTask] = deque()

_RES_LOCK = threading.Lock()
_RES_Q: Deque[_InferResult] = deque()

_WORKER_STARTED = False

_LAST_ACTIVITY_LOCK = threading.Lock()
_LAST_ACTIVITY_TS = time.time()

_INFLIGHT_LOCK = threading.Lock()
_INFLIGHT = 0

_LAST_CLEAR_LOCK = threading.Lock()
_LAST_CLEAR_TS = 0.0

_DBG_LOCK = threading.Lock()
_DBG_REQ_N = 0


def _dbg_level() -> int:
    v = os.environ.get("DIANYUN_DEBUG_LEVEL")
    if v is None:
        v = os.environ.get("DIANYUN_INFER_DEBUG", "0")
    try:
        return int(v)
    except Exception:
        return 0


def _dbg_every() -> int:
    try:
        return int(os.environ.get("DIANYUN_DEBUG_EVERY", "1"))
    except Exception:
        return 1


def _dbg(level: int, msg: str) -> None:
    if _dbg_level() < int(level):
        return
    try:
        print(msg, flush=True)
    except Exception:
        pass


def _dbg_next_req_id() -> int:
    global _DBG_REQ_N
    with _DBG_LOCK:
        _DBG_REQ_N += 1
        return int(_DBG_REQ_N)


def _touch_activity() -> None:
    global _LAST_ACTIVITY_TS
    with _LAST_ACTIVITY_LOCK:
        _LAST_ACTIVITY_TS = time.time()


def _get_last_activity() -> float:
    with _LAST_ACTIVITY_LOCK:
        return float(_LAST_ACTIVITY_TS)


def _inflight_inc() -> None:
    global _INFLIGHT
    with _INFLIGHT_LOCK:
        _INFLIGHT += 1


def _inflight_dec() -> None:
    global _INFLIGHT
    with _INFLIGHT_LOCK:
        _INFLIGHT = max(0, _INFLIGHT - 1)


def _inflight_get() -> int:
    with _INFLIGHT_LOCK:
        return int(_INFLIGHT)


def _mark_cleared_now() -> None:
    global _LAST_CLEAR_TS
    with _LAST_CLEAR_LOCK:
        _LAST_CLEAR_TS = time.time()


def _last_cleared_age_sec() -> float:
    with _LAST_CLEAR_LOCK:
        return float(time.time() - _LAST_CLEAR_TS)


def _q_limits() -> Tuple[int, int, str]:
    req_max = int(os.environ.get("DIANYUN_REQ_QUEUE_MAX", "4"))
    res_max = int(os.environ.get("DIANYUN_RES_QUEUE_MAX", "8"))
    drop_policy = str(os.environ.get("DIANYUN_QUEUE_DROP", "drop_oldest")).strip().lower()
    if drop_policy not in {"drop_oldest", "reject"}:
        drop_policy = "drop_oldest"
    return req_max, res_max, drop_policy


def _enqueue_task(task: _InferTask) -> Dict[str, Any]:
    req_max, _res_max, drop_policy = _q_limits()
    dropped = 0
    with _REQ_CV:
        if req_max > 0 and len(_REQ_Q) >= req_max:
            if drop_policy == "reject":
                return {
                    "status": "rejected",
                    "reason": "queue_full",
                    "request_id": int(task.request_id),
                    "queue_len": int(len(_REQ_Q)),
                }
            # drop_oldest
            while req_max > 0 and len(_REQ_Q) >= req_max:
                try:
                    _REQ_Q.popleft()
                    dropped += 1
                except Exception:
                    break

        _REQ_Q.append(task)
        _REQ_CV.notify(1)

        return {
            "status": "enqueued",
            "request_id": int(task.request_id),
            "queue_len": int(len(_REQ_Q)),
            "dropped": int(dropped),
        }


def _push_result(res: _InferResult) -> None:
    _req_max, res_max, _drop_policy = _q_limits()
    with _RES_LOCK:
        _RES_Q.append(res)
        if res_max > 0:
            while len(_RES_Q) > res_max:
                _RES_Q.popleft()


def _clear_queues(*, reason: str) -> None:
    with _REQ_CV:
        _REQ_Q.clear()
    with _RES_LOCK:
        _RES_Q.clear()
    _mark_cleared_now()
    if os.environ.get("DIANYUN_INFER_DEBUG", "0") == "1":
        try:
            print(f"[InferServer] queues cleared: reason={reason}")
        except Exception:
            pass


def _ensure_idle_watchdog_started() -> None:
    def _watchdog() -> None:
        idle_sec = float(os.environ.get("DIANYUN_IDLE_CLEAR_SEC", "0"))
        if idle_sec <= 0:
            return
        if os.environ.get("DIANYUN_INFER_DEBUG", "0") == "1":
            try:
                print(f"[InferServer] idle watchdog enabled: idle_clear_sec={idle_sec}")
            except Exception:
                pass
        while True:
            time.sleep(1.0)
            last = _get_last_activity()
            if (time.time() - last) < idle_sec:
                continue

            # Avoid clearing repeatedly and avoid clearing while worker is busy.
            if _inflight_get() > 0:
                continue
            if _last_cleared_age_sec() < idle_sec:
                continue

            # Only clear when there is something to clear.
            has_req = False
            has_res = False
            with _REQ_CV:
                has_req = bool(_REQ_Q)
            with _RES_LOCK:
                has_res = bool(_RES_Q)
            if not (has_req or has_res):
                continue

            _clear_queues(reason=f"idle>{idle_sec}s")
            _touch_activity()

    t = threading.Thread(target=_watchdog, name="idle-watchdog", daemon=True)
    t.start()


def _poll_result() -> Optional[_InferResult]:
    with _RES_LOCK:
        if not _RES_Q:
            return None
        return _RES_Q.popleft()


def _ensure_worker_started() -> None:
    global _WORKER_STARTED
    if _WORKER_STARTED:
        return

    def _worker_loop() -> None:
        preload = os.environ.get("DIANYUN_WORKER_PRELOAD", "1") == "1"
        if preload:
            try:
                t0 = time.time()
                if os.environ.get("DIANYUN_ENABLE_DET", "1") == "1":
                    _ = _ensure_det()
                if os.environ.get("DIANYUN_ENABLE_SEG", "1") == "1":
                    _ = _ensure_seg()
                if os.environ.get("DIANYUN_INFER_DEBUG", "0") == "1":
                    print(f"[InferServer] worker preload done: {(time.time() - t0):.3f}s", flush=True)

                try:
                    import torch

                    mem_log = os.environ.get("DIANYUN_GPU_MEM_LOG")
                    if mem_log is None:
                        mem_log = os.environ.get("DIANYUN_INFER_DEBUG", "0")
                    if mem_log == "1" and torch.cuda.is_available():
                        try:
                            dev_idx = int(torch.cuda.current_device())
                        except Exception:
                            dev_idx = 0
                        allocated = float(torch.cuda.memory_allocated(dev_idx) / (1024**3))
                        reserved = float(torch.cuda.memory_reserved(dev_idx) / (1024**3))
                        max_alloc = float(torch.cuda.max_memory_allocated(dev_idx) / (1024**3))
                        print(
                            "[InferServer] cuda mem after preload: "
                            f"dev={dev_idx} allocated={allocated:.2f}GB reserved={reserved:.2f}GB max_alloc={max_alloc:.2f}GB",
                            flush=True,
                        )
                except Exception:
                    pass
            except Exception as e:
                # Keep server alive; worker can still run and report errors per-task.
                try:
                    print(f"[InferServer] worker preload failed: {e}", flush=True)
                except Exception:
                    pass

        if os.environ.get("DIANYUN_INFER_DEBUG", "0") == "1":
            req_max, res_max, drop_policy = _q_limits()
            print(
                "[InferServer] worker started: "
                f"req_max={req_max} res_max={res_max} drop={drop_policy}",
                flush=True,
            )
        while True:
            with _REQ_CV:
                while not _REQ_Q:
                    _REQ_CV.wait(timeout=1.0)
                try:
                    task = _REQ_Q.popleft()
                except Exception:
                    continue

            _inflight_inc()
            _touch_activity()
            t_infer0 = time.time()

            try:
                frame = PointCloudFrame(
                    points_xyz=task.points_xyz,
                    intensity=task.intensity,
                    timestamp_ms=task.timestamp_ms,
                )
                det, seg = _infer(frame)
                payload: Dict[str, Any] = {}
                payload.update(_det_to_payload(det))
                payload.update(_seg_to_payload(seg))
                res = _InferResult(
                    request_id=task.request_id,
                    payload=payload,
                    error=None,
                    server_time_ms=int(time.time() * 1000),
                )
            except Exception as e:
                # Enhance error logging for troubleshooting
                err_str = str(e)
                if "out of memory" in err_str.lower():
                    print(f"[InferServer] CRITICAL: CUDA OOM detected! {err_str}", flush=True)
                    try:
                        import torch
                        if torch.cuda.is_available():
                            torch.cuda.empty_cache()
                    except Exception:
                        pass
                else:
                    print(f"[InferServer] Worker task failed: {err_str}", flush=True)
                    try:
                        import traceback
                        traceback.print_exc()
                    except Exception:
                        pass

                res = _InferResult(
                    request_id=task.request_id,
                    payload={"boxes": [], "labels": [], "classes": []},
                    error=str(e),
                    server_time_ms=int(time.time() * 1000),
                )
            finally:
                _inflight_dec()
                _touch_activity()

            if os.environ.get("DIANYUN_INFER_DEBUG", "0") == "1":
                try:
                    boxes_len = -1
                    if isinstance(res.payload, dict):
                        boxes_len = len(res.payload.get("boxes", []))
                    dt = time.time() - t_infer0
                    with _REQ_CV:
                        qlen = len(_REQ_Q)
                    with _RES_LOCK:
                        rlen = len(_RES_Q)
                    err = res.error
                    print(
                        "[InferServer] worker task done: "
                        f"request_id={int(task.request_id)} time={dt:.3f}s boxes={boxes_len} req_q={qlen} res_q={rlen} error={err or ''}",
                        flush=True,
                    )
                except Exception:
                    pass
            _push_result(res)

    t = threading.Thread(target=_worker_loop, name="infer-worker", daemon=True)
    t.start()
    _WORKER_STARTED = True


class _InferTask:
    def __init__(
        self,
        *,
        request_id: int,
        points_xyz: np.ndarray,
        intensity: Optional[np.ndarray],
        timestamp_ms: Optional[int],
    ) -> None:
        self.request_id = int(request_id)
        self.points_xyz = points_xyz
        self.intensity = intensity
        self.timestamp_ms = timestamp_ms


class _InferResult:
    def __init__(
        self,
        *,
        request_id: int,
        payload: Dict[str, Any],
        error: Optional[str],
        server_time_ms: int,
    ) -> None:
        self.request_id = int(request_id)
        self.payload = payload
        self.error = error
        self.server_time_ms = int(server_time_ms)


def _load_checkpoint_state_dict(path: str) -> Dict[str, Any]:
    import torch

    obj = torch.load(path, map_location="cpu")
    if isinstance(obj, dict):
        if "state_dict" in obj and isinstance(obj["state_dict"], dict):
            sd = obj["state_dict"]
        elif "model" in obj and isinstance(obj["model"], dict):
            sd = obj["model"]
        else:
            sd = obj
    else:
        raise TypeError(f"Unsupported checkpoint format: {type(obj)}")

    cleaned: Dict[str, Any] = {}
    for k, v in sd.items():
        if not isinstance(k, str):
            continue
        kk = k[7:] if k.startswith("module.") else k
        cleaned[kk] = v
    return cleaned


def _score_det_config(
    *,
    cfg_abs: str,
    ckpt_sd: Dict[str, Any],
) -> Tuple[float, Dict[str, int]]:
    from mmengine.config import Config
    from mmengine.registry import init_default_scope
    from mmdet3d.registry import MODELS

    cfg = Config.fromfile(cfg_abs)
    init_default_scope(cfg.get("default_scope", "mmdet3d"))
    model = MODELS.build(cfg.model)
    msd = model.state_dict()

    matched = 0
    size_mismatch = 0
    missing = 0
    unexpected = 0

    for k, mv in msd.items():
        if k not in ckpt_sd:
            missing += 1
            continue
        cv = ckpt_sd[k]
        try:
            if tuple(getattr(mv, "shape", ())) == tuple(getattr(cv, "shape", ())) and tuple(getattr(mv, "shape", ())) != ():
                matched += 1
            else:
                size_mismatch += 1
        except Exception:
            size_mismatch += 1

    for k in ckpt_sd.keys():
        if k not in msd:
            unexpected += 1

    stats = {
        "matched": matched,
        "size_mismatch": size_mismatch,
        "missing": missing,
        "unexpected": unexpected,
        "total_model_keys": int(len(msd)),
        "total_ckpt_keys": int(len(ckpt_sd)),
    }

    # Prefer shape matches strongly, penalize mismatches heavily.
    score = float(matched) - float(size_mismatch) * 5.0 - float(missing) * 0.1 - float(unexpected) * 0.1
    return score, stats


def _auto_select_det_config(*, repo_root: str, ckpt_abs: str) -> Tuple[str, Dict[str, int]]:
    rope_dir = os.path.join(repo_root, "det_model", "configs", "rope")
    candidates = []
    if os.path.isdir(rope_dir):
        for name in os.listdir(rope_dir):
            if not name.endswith(".py"):
                continue
            if name == "rope_dataset.py":
                continue
            if name.endswith("_rope.py"):
                continue
            if name.endswith("_rope_model.py"):
                candidates.append(os.path.join(rope_dir, name))
                continue
            if name.startswith("rope_det_model") and name.endswith(".py"):
                candidates.append(os.path.join(rope_dir, name))

    if not candidates:
        raise FileNotFoundError(f"No rope det configs found in: {rope_dir}")

    ckpt_sd = _load_checkpoint_state_dict(ckpt_abs)

    scored = []
    for cfg_abs in sorted(candidates):
        try:
            from mmengine.config import Config

            cfg_probe = Config.fromfile(cfg_abs)
            if not hasattr(cfg_probe, "model"):
                print(f"[InferServer] det_config skip (no model field): cfg={cfg_abs}")
                continue

            score, stats = _score_det_config(cfg_abs=cfg_abs, ckpt_sd=ckpt_sd)
            scored.append((score, cfg_abs, stats))
        except Exception as e:
            print(f"[InferServer] det_config skip (score failed): cfg={cfg_abs}, err={e}")

    if not scored:
        raise RuntimeError("No valid det configs to score; all candidates were skipped")

    scored.sort(key=lambda x: x[0], reverse=True)

    print("[InferServer] det_config candidates (top 5):")
    for score, cfg_abs, stats in scored[:5]:
        if stats.get("error"):
            print(f"  score={score:.1f} cfg={cfg_abs} error")
        else:
            print(
                "  "
                f"score={score:.1f} matched={stats['matched']} size_mismatch={stats['size_mismatch']} missing={stats['missing']} unexpected={stats['unexpected']} "
                f"cfg={cfg_abs}"
            )

    best_score, best_cfg_abs, best_stats = scored[0]
    if best_stats.get("error"):
        raise RuntimeError("Failed to score det configs; see logs above")
    print(
        "[InferServer] det_config selected: "
        f"cfg={best_cfg_abs} score={best_score:.1f} matched={best_stats['matched']} size_mismatch={best_stats['size_mismatch']} missing={best_stats['missing']} unexpected={best_stats['unexpected']}"
    )
    return best_cfg_abs, best_stats


def _normalize_points_to_range(
    pts: np.ndarray,
    *,
    target_range: Tuple[float, float, float, float, float, float],
) -> np.ndarray:
    x_min, y_min, z_min, x_max, y_max, z_max = [float(v) for v in target_range]
    if pts.size == 0:
        return pts

    p = np.ascontiguousarray(pts, dtype=np.float32)

    # Robust centering (helps with outliers)
    center = np.median(p, axis=0)
    p0 = p - center

    # Fit XY into range while preserving aspect ratio
    half_x = (x_max - x_min) / 2.0
    half_y = (y_max - y_min) / 2.0
    xy_lim = float(min(half_x, half_y))
    max_abs_xy = float(np.max(np.abs(p0[:, :2]))) if p0.shape[0] > 0 else 1.0
    if max_abs_xy < 1e-6:
        scale_xy = 1.0
    else:
        scale_xy = max_abs_xy / (xy_lim * 0.98)
    p0[:, 0] = p0[:, 0] / scale_xy
    p0[:, 1] = p0[:, 1] / scale_xy

    # Fit Z into range
    half_z = (z_max - z_min) / 2.0
    z_lim = float(half_z)
    max_abs_z = float(np.max(np.abs(p0[:, 2]))) if p0.shape[0] > 0 else 1.0
    if max_abs_z < 1e-6:
        scale_z = 1.0
    else:
        scale_z = max_abs_z / (z_lim * 0.98)
    p0[:, 2] = p0[:, 2] / scale_z

    # Shift to target center
    target_center = np.array(
        [(x_min + x_max) / 2.0, (y_min + y_max) / 2.0, (z_min + z_max) / 2.0],
        dtype=np.float32,
    )
    out = p0 + target_center

    # Clip to range (avoid voxelization dropping everything)
    out[:, 0] = np.clip(out[:, 0], x_min, x_max)
    out[:, 1] = np.clip(out[:, 1], y_min, y_max)
    out[:, 2] = np.clip(out[:, 2], z_min, z_max)
    return out.astype(np.float32)


def _align_det_points(pts: np.ndarray) -> np.ndarray:
    p = np.asarray(pts)
    if p.ndim != 2:
        raise ValueError(f"det points must be 2D array, got shape={getattr(p, 'shape', None)}")
    if p.shape[1] < 3:
        raise ValueError(f"det points must have at least 3 columns (xyz), got shape={p.shape}")
    if p.shape[1] != 3:
        p = p[:, :3]
    return np.ascontiguousarray(p, dtype=np.float32)


def _ensure_det():
    global _DET
    with _DET_LOCK:
        if _DET is None:
            det_cfg = os.environ.get(
                "DIANYUN_DET_CONFIG",
                "",
            )
            det_ckpt = os.environ.get(
                "DIANYUN_DET_CKPT",
                "det_model/pretrained/best_Kitti metric_All_3D_AP40_epoch_75.pth",
            )
            device = os.environ.get("DIANYUN_DET_DEVICE", "cuda:0")

            repo_root = os.path.abspath(os.path.dirname(__file__))
            sys.path.insert(0, os.path.join(repo_root, "det_model"))

            from mmdet3d.apis import init_model

            ckpt_abs = os.path.join(repo_root, det_ckpt)
            if not os.path.exists(ckpt_abs):
                raise FileNotFoundError(f"det_model checkpoint not found: {ckpt_abs}")

            det_cfg = str(det_cfg or "").strip()
            # Hardcode: always auto-select when DIANYUN_DET_CONFIG is not provided.
            # This avoids mismatches between checkpoint and config in deployment.
            if not det_cfg:
                cfg_abs, _stats = _auto_select_det_config(repo_root=repo_root, ckpt_abs=ckpt_abs)
            else:
                cfg_abs = os.path.join(repo_root, det_cfg)

            if not os.path.exists(cfg_abs):
                raise FileNotFoundError(f"det_model config not found: {cfg_abs}")

            print(f"[InferServer] Loading det_model: cfg={cfg_abs}, ckpt={ckpt_abs}, device={device}")
            try:
                from mmengine.config import Config

                det_cfg_obj: Any = Config.fromfile(cfg_abs)
                if not _cfg_has_test_pipeline(det_cfg_obj):
                    rope_dataset_abs = os.path.join(repo_root, "det_model", "configs", "rope", "rope_dataset.py")
                    if os.path.exists(rope_dataset_abs):
                        rope_dataset_obj: Any = Config.fromfile(rope_dataset_abs)

                        # Merge only missing keys to keep the selected model definition.
                        merged = det_cfg_obj.copy()
                        for k in (
                            "train_dataloader",
                            "val_dataloader",
                            "test_dataloader",
                            "train_pipeline",
                            "test_pipeline",
                            "eval_pipeline",
                            "dataset_type",
                            "data_root",
                            "class_names",
                            "metainfo",
                            "input_modality",
                        ):
                            try:
                                if getattr(merged, k, None) is None and getattr(rope_dataset_obj, k, None) is not None:
                                    setattr(merged, k, getattr(rope_dataset_obj, k))
                            except Exception:
                                pass

                        det_cfg_obj = merged
                        print(
                            "[InferServer] det_model cfg missing test pipeline; "
                            f"auto-merged rope_dataset.py into cfg={cfg_abs}"
                        )

                _DET = init_model(det_cfg_obj, ckpt_abs, device=device)
            except RuntimeError as e:
                msg = str(e)
                if ("out of memory" in msg.lower()) and os.environ.get("DIANYUN_DET_FALLBACK_CPU", "1") == "1":
                    print(f"[InferServer] det_model CUDA OOM, falling back to CPU: {e}")
                    _DET = init_model(det_cfg_obj, ckpt_abs, device="cpu")
                else:
                    raise

            try:
                # Ensure torch uses the same cuda device for memory stats.
                import torch

                dev = str(device)
                if dev.startswith("cuda") and torch.cuda.is_available():
                    try:
                        if ":" in dev:
                            torch.cuda.set_device(int(dev.split(":", 1)[1]))
                        else:
                            torch.cuda.set_device(0)
                    except Exception:
                        pass
            except Exception:
                pass

            # Definitive device check (avoid guessing from Windows Task Manager).
            try:
                import torch

                cuda_ok = bool(torch.cuda.is_available())
                pdev = None
                try:
                    p = next(_DET.parameters())  # type: ignore[attr-defined]
                    pdev = str(getattr(p, "device", None))
                except Exception:
                    pdev = "unknown"
                _dbg(1, f"[InferServer] det_model device_check: torch_cuda={int(cuda_ok)} param_device={pdev}")
            except Exception:
                pass

            # Allow overriding detection thresholds to quickly validate the pipeline.
            # These map to config.model.test_cfg in rope_det_model_a1.py.
            try:
                score_thr = float(os.environ.get("DIANYUN_DET_SCORE_THR", "0.01"))
                nms_thr = float(os.environ.get("DIANYUN_DET_NMS_THR", "0.2"))
                max_num = int(os.environ.get("DIANYUN_DET_MAX_NUM", "200"))
                nms_pre = int(os.environ.get("DIANYUN_DET_NMS_PRE", "1000"))
                if hasattr(_DET, "cfg") and getattr(_DET.cfg, "model", None) is not None:
                    test_cfg = _DET.cfg.model.get("test_cfg", None)
                    if isinstance(test_cfg, dict):
                        test_cfg["score_thr"] = score_thr
                        test_cfg["nms_thr"] = nms_thr
                        test_cfg["max_num"] = max_num
                        test_cfg["nms_pre"] = nms_pre
                        _dbg(
                            1,
                            "[InferServer] det_model test_cfg override: "
                            f"score_thr={score_thr}, nms_thr={nms_thr}, nms_pre={nms_pre}, max_num={max_num}",
                        )
            except Exception as e:
                print(f"[InferServer] det_model test_cfg override failed: {e}")
        return _DET


def _ensure_seg():
    global _SEG
    with _SEG_LOCK:
        if _SEG is None:
            dgt_ckpt = os.environ.get(
                "DIANYUN_SEG_CKPT",
                "DGT-wire-code/pretrained/model_DGT.t7",
            )
            # Default to CPU to avoid competing with det_model GPU memory.
            device = os.environ.get("DIANYUN_SEG_DEVICE", "cpu")
            max_points = int(os.environ.get("DIANYUN_SEG_MAX_POINTS", "20000"))

            repo_root = os.path.abspath(os.path.dirname(__file__))
            sys.path.insert(0, os.path.join(repo_root, "DGT-wire-code"))

            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception:
                pass

            import torch
            import model as dgt_model

            class Args:
                def __init__(self):
                    self.k = 40
                    self.emb_dims = 1024
                    self.dropout = 0.5

            args = Args()
            m = dgt_model.DGCNN_semseg_s3dis(args)

            ckpt_abs = os.path.join(repo_root, dgt_ckpt)
            if not os.path.exists(ckpt_abs):
                raise FileNotFoundError(f"DGT checkpoint not found: {ckpt_abs}")

            state_dict = torch.load(ckpt_abs, map_location="cpu")
            new_state_dict: Dict[str, Any] = {}
            for k, v in state_dict.items():
                if isinstance(k, str) and k.startswith("module."):
                    new_state_dict[k[7:]] = v
                else:
                    new_state_dict[k] = v
            m.load_state_dict(new_state_dict, strict=True)
            try:
                m.to(torch.device(device))
            except RuntimeError as e:
                msg = str(e)
                if ("out of memory" in msg.lower()) and os.environ.get("DIANYUN_SEG_FALLBACK_CPU", "1") == "1":
                    print(f"[InferServer] seg_model CUDA OOM, falling back to CPU: {e}")
                    device = "cpu"
                    m.to(torch.device(device))
                else:
                    raise
            m.eval()

            print(f"[InferServer] Loaded DGT model: ckpt={ckpt_abs}, device={device}, max_points={max_points}")
            _SEG = {
                "model": m,
                "device": torch.device(device),
                "max_points": max_points,
            }
        return _SEG


def _det_to_payload(det: DetectionResult) -> Dict[str, Any]:
    boxes = []
    for b in det.boxes:
        boxes.append(
            {
                "defect_id": int(b.defect_id),
                "defect_type": str(b.defect_type),
                "confidence": float(b.confidence),
                "center_xyz": [float(b.center_xyz[0]), float(b.center_xyz[1]), float(b.center_xyz[2])],
                "size_xyz": [float(b.size_xyz[0]), float(b.size_xyz[1]), float(b.size_xyz[2])],
            }
        )
    return {"boxes": boxes}


def _seg_to_payload(seg: SegmentationResult) -> Dict[str, Any]:
    labels = seg.labels
    if labels is None:
        labels = np.empty((0,), dtype=np.int32)
    labels_i = np.asarray(labels, dtype=np.int32)
    return {
        "labels": labels_i.tolist(),
        "classes": list(getattr(seg, "classes", []) or []),
    }


def _infer(frame: PointCloudFrame) -> Tuple[DetectionResult, SegmentationResult]:
    # NOTE:
    # - Current Windows client uses DIANYUN_REMOTE_INFER to route here.
    # - This server is expected to run in WSL with CUDA/torch installed.
    #
    enable_det = os.environ.get("DIANYUN_ENABLE_DET", "1") == "1"
    enable_seg = os.environ.get("DIANYUN_ENABLE_SEG", "1") == "1"

    det_model = _ensure_det() if enable_det else None
    seg_pack = _ensure_seg() if enable_seg else None

    det_param_dev = "none"
    try:
        if det_model is not None:
            p = next(det_model.parameters())  # type: ignore[attr-defined]
            det_param_dev = str(getattr(p, "device", None))
    except Exception:
        det_param_dev = "unknown"

    _dbg(
        1,
        "[InferServer] infer flags: "
        f"enable_det={int(enable_det)} enable_seg={int(enable_seg)} det_loaded={int(det_model is not None)} seg_loaded={int(seg_pack is not None)} det_param_device={det_param_dev}",
    )

    if det_model is not None:
        from mmdet3d.apis import inference_detector

    pts = np.ascontiguousarray(frame.points_xyz, dtype=np.float32)

    try:
        if _dbg_level() >= 3:
            mn0 = pts.min(axis=0)
            mx0 = pts.max(axis=0)
            _dbg(
                3,
                "[InferServer] input stats: "
                f"n={int(pts.shape[0])} x={mn0[0]:.3f}..{mx0[0]:.3f} y={mn0[1]:.3f}..{mx0[1]:.3f} z={mn0[2]:.3f}..{mx0[2]:.3f}",
            )
    except Exception:
        pass

    # The rope det_model is trained with a fixed point_cloud_range.
    # If the incoming points are normalized differently (e.g. z exceeds 0.3),
    # voxelization will drop most points and detection becomes empty.
    det_range = (
        float(os.environ.get("DIANYUN_DET_X_MIN", "-1.2")),
        float(os.environ.get("DIANYUN_DET_Y_MIN", "-1.2")),
        float(os.environ.get("DIANYUN_DET_Z_MIN", "-0.6")),
        float(os.environ.get("DIANYUN_DET_X_MAX", "1.2")),
        float(os.environ.get("DIANYUN_DET_Y_MAX", "1.2")),
        float(os.environ.get("DIANYUN_DET_Z_MAX", "0.3")),
    )
    norm_mode = str(os.environ.get("DIANYUN_DET_NORM_MODE", "auto")).strip().lower()
    if norm_mode not in {"auto", "always", "off"}:
        norm_mode = "auto"
    if os.environ.get("DIANYUN_DET_DISABLE_NORM", "0") == "1":
        norm_mode = "off"

    norm_reason = ""
    if norm_mode == "off":
        pts_det = pts
        norm_reason = "off"
    elif norm_mode == "always":
        pts_det = _normalize_points_to_range(pts, target_range=det_range)
        norm_reason = "always"
    else:
        # auto: only normalize when points are largely outside the target range
        try:
            mn0 = pts.min(axis=0)
            mx0 = pts.max(axis=0)
            x_min, y_min, z_min, x_max, y_max, z_max = det_range
            outside = (
                (mn0[0] < x_min) or (mx0[0] > x_max) or (mn0[1] < y_min) or (mx0[1] > y_max) or (mn0[2] < z_min) or (mx0[2] > z_max)
            )
            pts_det = _normalize_points_to_range(pts, target_range=det_range) if outside else pts
            norm_reason = "auto_outside" if outside else "auto_in_range"
        except Exception:
            pts_det = _normalize_points_to_range(pts, target_range=det_range)
            norm_reason = "auto_error"

    _dbg(2, f"[InferServer] det_norm: mode={norm_mode} reason={norm_reason} det_range={tuple(float(x) for x in det_range)}")

    # mmdet3d detectors can be extremely slow on very large point clouds.
    # Downsample to a manageable size for real-time validation.
    det_max_points = int(os.environ.get("DIANYUN_DET_MAX_POINTS", "120000"))
    before_n = int(pts_det.shape[0])
    if det_max_points > 0 and int(pts_det.shape[0]) > det_max_points:
        idx_det = np.random.choice(int(pts_det.shape[0]), det_max_points, replace=False)
        pts_det = pts_det[idx_det]

    pts_det = _align_det_points(pts_det)
    after_n = int(pts_det.shape[0])
    if before_n != after_n:
        _dbg(2, f"[InferServer] det_downsample: before={before_n} after={after_n} max={det_max_points}")

    try:
        if _dbg_level() >= 1:
            mn = pts_det.min(axis=0)
            mx = pts_det.max(axis=0)
            _dbg(
                1,
                f"[InferServer] det_input range x={mn[0]:.3f}..{mx[0]:.3f} y={mn[1]:.3f}..{mx[1]:.3f} z={mn[2]:.3f}..{mx[2]:.3f} n={pts_det.shape[0]}",
            )
    except Exception:
        pass

    det = DetectionResult(boxes=[])
    if det_model is not None:
        import time
        import torch
        t0 = time.time()
        try:
            if torch.cuda.is_available():
                torch.cuda.synchronize()
        except Exception:
            pass
        t1 = time.time()
        _dbg(1, "[InferServer] det_infer begin")
        try:
            det_res = inference_detector(det_model, pts_det)
        except Exception as e:
            _dbg(1, f"[InferServer] det_infer exception: {e}")
            try:
                import traceback

                traceback.print_exc()
            except Exception:
                pass
            raise
        try:
            if torch.cuda.is_available():
                torch.cuda.synchronize()
        except Exception:
            pass
        t2 = time.time()
        _dbg(1, f"[InferServer] det_infer end time={(t2 - t1):.3f}s (sync_pre={(t1 - t0):.3f}s)")

        try:
            mem_log = os.environ.get("DIANYUN_GPU_MEM_LOG")
            if mem_log is None:
                mem_log = "1" if _dbg_level() >= 2 else "0"
            if mem_log == "1" and torch.cuda.is_available():
                try:
                    dev_idx = int(torch.cuda.current_device())
                except Exception:
                    dev_idx = 0
                allocated = float(torch.cuda.memory_allocated(dev_idx) / (1024**3))
                reserved = float(torch.cuda.memory_reserved(dev_idx) / (1024**3))
                max_alloc = float(torch.cuda.max_memory_allocated(dev_idx) / (1024**3))
                _dbg(
                    2,
                    "[InferServer] cuda mem after det: "
                    f"dev={dev_idx} allocated={allocated:.2f}GB reserved={reserved:.2f}GB max_alloc={max_alloc:.2f}GB",
                )
        except Exception:
            pass

        boxes: list[DefectBox] = []
        try:
            pred = det_res.pred_instances_3d
            bboxes = pred.bboxes_3d.tensor.cpu().numpy() if hasattr(pred, "bboxes_3d") else np.zeros((0, 7), dtype=np.float32)
            scores = pred.scores_3d.cpu().numpy() if hasattr(pred, "scores_3d") else np.zeros((bboxes.shape[0],), dtype=np.float32)
            labels = pred.labels_3d.cpu().numpy() if hasattr(pred, "labels_3d") else np.zeros((bboxes.shape[0],), dtype=np.int64)

            if scores.size:
                _dbg(
                    1,
                    f"[InferServer] det_raw: num={int(bboxes.shape[0])}, score=min={float(scores.min()):.4f} "
                    f"p50={float(np.median(scores)):.4f} max={float(scores.max()):.4f}",
                )
            else:
                _dbg(1, "[InferServer] det_raw: num=0")

            try:
                if _dbg_level() >= 3 and labels.size:
                    uniq, cnt = np.unique(labels.astype(np.int64), return_counts=True)
                    hist = {int(k): int(v) for k, v in zip(uniq.tolist(), cnt.tolist())}
                    _dbg(3, f"[InferServer] det_raw labels_hist={hist}")
            except Exception:
                pass

            type_map = {0: "磨损", 1: "断丝"}
            for i in range(int(bboxes.shape[0])):
                x, y, z, dx, dy, dz, _yaw = [float(v) for v in bboxes[i].tolist()]
                conf = float(scores[i]) if i < len(scores) else 0.0
                cls_id = int(labels[i]) if i < len(labels) else 0
                boxes.append(
                    DefectBox(
                        defect_id=i + 1,
                        defect_type=type_map.get(cls_id, f"cls_{cls_id}"),
                        confidence=conf,
                        center_xyz=(x, y, z),
                        size_xyz=(dx, dy, dz),
                    )
                )
        except Exception as e:
            _dbg(1, f"[InferServer] det_model parse error: {e}")
            try:
                import traceback

                traceback.print_exc()
            except Exception:
                pass

        det = DetectionResult(boxes=boxes)

    # DGT segmentation (point-wise). For performance, we run on a subsample and
    # map back by indices. Unselected points will be background(0).
    n = int(pts.shape[0])
    labels_out = np.zeros((n,), dtype=np.int32)
    seg = SegmentationResult(labels=labels_out, classes=["背景", "缺陷"])
    if seg_pack is not None:
        import torch
        import time

        m = seg_pack["model"]
        device = seg_pack["device"]
        max_points = int(seg_pack["max_points"])

        t_seg0 = time.time()
        try:
            if torch.cuda.is_available():
                torch.cuda.synchronize()
        except Exception:
            pass

        if n >= 10:
            if n > max_points:
                idx = np.random.choice(n, max_points, replace=False)
            else:
                idx = np.arange(n, dtype=np.int64)

            pts_sampled = pts[idx]
            pts_9 = np.concatenate([pts_sampled, np.zeros((pts_sampled.shape[0], 6), dtype=np.float32)], axis=1)
            pts_tensor = torch.from_numpy(pts_9.astype(np.float32)).transpose(1, 0).unsqueeze(0).to(device)
            with torch.no_grad():
                seg_pred = m(pts_tensor)
            pred_choice = seg_pred.data.max(1)[1].detach().cpu().numpy()[0].astype(np.int32)
            # Map DGT's non-zero parts to defect(1)
            labels_out[idx] = (pred_choice > 0).astype(np.int32)
            seg = SegmentationResult(labels=labels_out, classes=["背景", "缺陷"])

        try:
            if torch.cuda.is_available():
                torch.cuda.synchronize()
        except Exception:
            pass
        t_seg1 = time.time()
        _dbg(1, f"[InferServer] seg_infer end time={(t_seg1 - t_seg0):.3f}s device={device}")

    return det, seg


def main() -> int:
    os.environ.setdefault("DIANYUN_INFER_DEBUG", "1")
    os.environ.setdefault("DIANYUN_DEBUG_LEVEL", os.environ.get("DIANYUN_INFER_DEBUG", "0"))
    os.environ.setdefault("DIANYUN_DEBUG_EVERY", "1")
    os.environ.setdefault("DIANYUN_INFER_BIND", "0.0.0.0")
    os.environ.setdefault("DIANYUN_INFER_PORT", "5566")
    # 0 means unlimited (accept backlog). Use idle watchdog to clean up on client exit/crash.
    os.environ.setdefault("DIANYUN_REQ_QUEUE_MAX", "0")
    os.environ.setdefault("DIANYUN_RES_QUEUE_MAX", "0")
    os.environ.setdefault("DIANYUN_QUEUE_DROP", "reject")
    os.environ.setdefault("DIANYUN_IDLE_CLEAR_SEC", "0")
    os.environ.setdefault("DIANYUN_WORKER_PRELOAD", "1")
    os.environ.setdefault("DIANYUN_DET_AUTO_SELECT", "1")
    os.environ.setdefault(
        "DIANYUN_DET_CKPT",
        "det_model/pretrained/best_Kitti metric_All_3D_AP40_epoch_75.pth",
    )
    os.environ.setdefault("DIANYUN_DET_DEVICE", "cuda:0")
    os.environ.setdefault("DIANYUN_ENABLE_DET", "1")
    os.environ.setdefault("DIANYUN_ENABLE_SEG", "1")
    os.environ.setdefault("DIANYUN_SEG_CKPT", "DGT-wire-code/pretrained/model_DGT.t7")
    os.environ.setdefault("DIANYUN_SEG_DEVICE", "cuda:0")
    os.environ.setdefault("DIANYUN_SEG_MAX_POINTS", "20000")
    os.environ.setdefault("DIANYUN_DET_MAX_POINTS", "120000")

    host = os.environ.get("DIANYUN_INFER_BIND", "0.0.0.0")
    port = int(os.environ.get("DIANYUN_INFER_PORT", "5566"))
    addr = f"tcp://{host}:{port}"

    ctx = zmq.Context.instance()
    sock = ctx.socket(zmq.REP)
    sock.bind(addr)

    print(f"[InferServer] Listening on {addr}")
    print("[InferServer] WSL side: uses CUDA/torch here. Windows should connect via tcp.")
    print(f"[InferServer] DIANYUN_DET_CONFIG={os.environ.get('DIANYUN_DET_CONFIG')}")
    print(f"[InferServer] DIANYUN_DET_CKPT={os.environ.get('DIANYUN_DET_CKPT')}")
    print(f"[InferServer] DIANYUN_DET_DEVICE={os.environ.get('DIANYUN_DET_DEVICE')}")
    print(f"[InferServer] DIANYUN_SEG_CKPT={os.environ.get('DIANYUN_SEG_CKPT')}")
    print(f"[InferServer] DIANYUN_SEG_DEVICE={os.environ.get('DIANYUN_SEG_DEVICE')}")
    print(f"[InferServer] DIANYUN_SEG_MAX_POINTS={os.environ.get('DIANYUN_SEG_MAX_POINTS')}")
    print(f"[InferServer] DIANYUN_REQ_QUEUE_MAX={os.environ.get('DIANYUN_REQ_QUEUE_MAX')}")
    print(f"[InferServer] DIANYUN_RES_QUEUE_MAX={os.environ.get('DIANYUN_RES_QUEUE_MAX')}")
    print(f"[InferServer] DIANYUN_QUEUE_DROP={os.environ.get('DIANYUN_QUEUE_DROP')}")
    print(f"[InferServer] DIANYUN_IDLE_CLEAR_SEC={os.environ.get('DIANYUN_IDLE_CLEAR_SEC')}")
    print(f"[InferServer] DIANYUN_WORKER_PRELOAD={os.environ.get('DIANYUN_WORKER_PRELOAD')}")

    _ensure_worker_started()
    _ensure_idle_watchdog_started()

    # Avoid preloading models by default to reduce startup GPU memory pressure.
    if os.environ.get("DIANYUN_PRELOAD_MODELS", "0") == "1":
        if os.environ.get("DIANYUN_ENABLE_DET", "1") == "1":
            _ = _ensure_det()
        if os.environ.get("DIANYUN_ENABLE_SEG", "1") == "1":
            _ = _ensure_seg()

    while True:
        header = sock.recv_json()
        pts_bytes = sock.recv()

        _touch_activity()

        op = str(header.get("op") or "").strip().lower()
        request_id = int(header.get("request_id") or 0)
        local_req_n = _dbg_next_req_id()
        do_sample_log = True
        try:
            every = max(1, _dbg_every())
            do_sample_log = (local_req_n % every) == 0
        except Exception:
            do_sample_log = True

        pts_shape = tuple(header["points_shape"])
        points_xyz = np.frombuffer(pts_bytes, dtype=np.float32).reshape(pts_shape)

        if do_sample_log:
            try:
                # Avoid spamming logs for poll requests (points_shape=(0,3)).
                if not (op == "poll" and int(points_xyz.shape[0]) == 0):
                    with _REQ_CV:
                        qlen = int(len(_REQ_Q))
                    with _RES_LOCK:
                        rlen = int(len(_RES_Q))
                    _dbg(
                        1,
                        f"[InferServer] Received request: n={local_req_n} op={op or 'legacy'} request_id={request_id} points_shape={pts_shape} pts_n={int(points_xyz.shape[0])} req_q={qlen} res_q={rlen}",
                    )
            except Exception:
                pass

        intensity = None
        if header.get("has_intensity"):
            inten_bytes = sock.recv()
            intensity = np.frombuffer(inten_bytes, dtype=np.float32)

        ts_ms = header.get("timestamp_ms")
        timestamp_ms = int(ts_ms) if ts_ms is not None else None

        if op == "enqueue":
            task = _InferTask(
                request_id=request_id,
                points_xyz=points_xyz,
                intensity=intensity,
                timestamp_ms=timestamp_ms,
            )
            ack = _enqueue_task(task)
            sock.send_json({"op": "enqueue", **ack})
            continue

        if op == "poll":
            res = _poll_result()
            if res is None:
                sock.send_json({"op": "poll", "status": "empty"})
                continue
            out = dict(res.payload)
            out["op"] = "poll"
            out["status"] = "ok" if not res.error else "error"
            out["request_id"] = int(res.request_id)
            out["server_time_ms"] = int(res.server_time_ms)
            if res.error:
                out["error"] = str(res.error)
            sock.send_json(out)
            continue

        # Legacy mode (backward compatible): synchronous infer per request.
        frame = PointCloudFrame(points_xyz=points_xyz, intensity=intensity, timestamp_ms=timestamp_ms)
        try:
            det, seg = _infer(frame)
            payload: Dict[str, Any] = {"request_id": request_id}
            payload.update(_det_to_payload(det))
            payload.update(_seg_to_payload(seg))

            if os.environ.get("DIANYUN_INFER_DEBUG", "0") == "1":
                try:
                    print(
                        f"[InferServer] Reply: boxes={len(det.boxes)} labels={int(len(seg.labels)) if seg.labels is not None else 0}"
                    )
                except Exception:
                    pass
            sock.send_json(payload)
        except Exception as e:
            try:
                print(f"[InferServer] infer error: {e}")
            except Exception:
                pass
            sock.send_json({"error": str(e), "request_id": request_id, "boxes": [], "labels": [], "classes": []})


if __name__ == "__main__":
    raise SystemExit(main())
