"""
camera.py — background camera worker: frame capture, YOLO inference,
            auto DB inserts, and pending arrow events for the Gradio timer.
"""
from __future__ import annotations

import threading
import time
from datetime import datetime
from pathlib import Path

import cv2

from ui.api_client import _safe_get, _safe_post
from ui.constants import (
    CAM_ARROW_EVENTS,
    CAM_CAPTURE_FPS,
    CAM_CAPTURE_HEIGHT,
    CAM_CAPTURE_WIDTH,
    CAM_COOLDOWN_DEFAULT,
    CAM_DISPLAY_HEIGHT,
    CAM_DISPLAY_WIDTH,
    CAM_IOU,
    CAM_INFERENCE_SLEEP,
    CAM_NO_FRAME_SLEEP,
    CAM_POST_TRIGGER_PAUSE,
    CAM_STABLE_THRESHOLD,
    QUARTER_MAP,
)

# Shared state dict — read/written by camera thread and Gradio timer callbacks.
# Safe for single-user RPi deployment (no concurrent sessions).
_cam_shared: dict = {
    "active":         False,
    "frame_rgb":      None,
    "game_id":        None,
    "quarter":        "1st",
    "last_insert":    {},
    "cooldown_s":     CAM_COOLDOWN_DEFAULT,
    "status":         "off",
    "pending_events": [],
}

_cam_model      = None
_cam_model_lock = threading.Lock()


def _get_cam_model(model_path: str):
    global _cam_model
    with _cam_model_lock:
        if _cam_model is None:
            from models.yolo_detector import YoloDroneModel
            _cam_model = YoloDroneModel(Path(model_path))
    return _cam_model


def _auto_insert_record(class_name: str, game_id, quarter: str) -> None:
    """Insert one DB record for a camera-detected class."""
    classes_data, _ = _safe_get("action_types")
    id_class = next(
        (c["id"] for c in (classes_data or []) if c["class_name"] == class_name), None
    )
    if id_class is None:
        return
    _safe_post("records", {
        "id_game":   int(game_id),
        "id_class":  id_class,
        "timestamp": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "quarter":   QUARTER_MAP.get(quarter, 1),
    })


def _camera_worker(camera_device: str, camera_index: int, model_path: str, conf: float) -> None:
    """Background thread: capture → YOLO → store frame → auto-insert detections."""
    try:
        from inputs.camera_devices import resolve_camera_source
        source = resolve_camera_source(camera_device, camera_index)
    except Exception:
        source = camera_index

    cap = cv2.VideoCapture(source, cv2.CAP_V4L2)
    if not cap.isOpened():
        cap = cv2.VideoCapture(camera_index)
    if not cap.isOpened():
        _cam_shared["status"] = "no-camera"
        _cam_shared["active"] = False
        return

    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  CAM_CAPTURE_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_CAPTURE_HEIGHT)
    cap.set(cv2.CAP_PROP_FPS,          CAM_CAPTURE_FPS)

    try:
        model = _get_cam_model(model_path)
    except Exception:
        cap.release()
        _cam_shared["status"] = "model-error"
        _cam_shared["active"] = False
        return

    # Capture thread: grabs frames as fast as the camera allows so the
    # display stays live independently of YOLO inference speed.
    _latest_raw: dict = {"frame": None}

    def _capture_loop() -> None:
        while _cam_shared["active"]:
            ok, bgr = cap.read()
            if ok and bgr is not None:
                rgb   = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                small = cv2.resize(rgb, (CAM_DISPLAY_WIDTH, CAM_DISPLAY_HEIGHT))
                small = cv2.flip(small, 1)  # mirror so Ball Left/Right match reality
                _latest_raw["frame"]      = small
                _cam_shared["frame_rgb"]  = small

    capture_thread = threading.Thread(target=_capture_loop, daemon=True)
    capture_thread.start()

    # Inference loop: runs YOLO on the latest captured frame.
    # _stable_track: class_name → first-seen timestamp for continuous detections.
    # A detection only triggers an action after being held for CAM_STABLE_THRESHOLD s.
    _stable_track: dict = {}
    _cam_shared["status"] = "running"
    try:
        while _cam_shared["active"]:
            raw = _latest_raw.get("frame")
            if raw is None:
                time.sleep(CAM_NO_FRAME_SLEEP)
                continue

            try:
                result   = model.run(raw, conf=conf, iou=CAM_IOU)
                counts   = result.payload.get("counts", {}) or {}
                _cam_shared["frame_rgb"] = result.annotated_rgb
            except Exception:
                counts = {}

            time.sleep(CAM_INFERENCE_SLEEP)

            now_t        = time.time()
            current_name = next(iter(counts), None)  # at most one class (highest-conf box)

            for gone in [k for k in _stable_track if k != current_name]:
                del _stable_track[gone]

            if current_name:
                if current_name not in _stable_track:
                    _stable_track[current_name] = now_t
                stable_s = now_t - _stable_track[current_name]
            else:
                stable_s = 0.0

            game_id  = _cam_shared.get("game_id")
            quarter  = _cam_shared.get("quarter", "1st")
            cooldown = float(_cam_shared.get("cooldown_s", CAM_COOLDOWN_DEFAULT))

            if game_id and current_name and stable_s >= CAM_STABLE_THRESHOLD:
                last_t = _cam_shared["last_insert"].get(current_name, 0.0)
                if now_t - last_t >= cooldown:
                    _cam_shared["last_insert"][current_name] = now_t
                    try:
                        _auto_insert_record(current_name, game_id, quarter)
                    except Exception:
                        pass
                    if current_name in CAM_ARROW_EVENTS:
                        _cam_shared["pending_events"].append(current_name)
                    _stable_track.clear()
                    time.sleep(CAM_POST_TRIGGER_PAUSE)
    finally:
        _cam_shared["active"] = False
        capture_thread.join(timeout=2)
        cap.release()
        _cam_shared["status"] = "off"
        _cam_shared["frame_rgb"] = None
