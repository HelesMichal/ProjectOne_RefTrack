"""
Operating page — step-by-step setup and usage tutorial.
"""
from __future__ import annotations
import os

import cv2
import gradio as gr
import numpy as np
import gradio as gr
import PIL.Image as Image
from ultralytics import YOLO
import time

from config import AppConfig

_model: YOLO | None = None


def _get_model(cfg: AppConfig) -> YOLO:
    global _model
    if _model is None:
        _model = YOLO(cfg.model_path)
    return _model


def _predict_image(img, conf_threshold: float, cfg: AppConfig):
    if img is None:
        return None, "No image provided"
    model = _get_model(cfg)
    result = model.predict(source=img, conf=conf_threshold, imgsz=640)[0]
    im = Image.fromarray(result.plot()[..., ::-1])  # BGR→RGB; remove slice if colors wrong
    if not result.boxes:
        return im, "No detection"
    best = max(result.boxes, key=lambda b: float(b.conf))
    return im, f"Predicted: {model.names[int(best.cls)]} ({float(best.conf):.2%})"

# def _resolve_camera(cfg: AppConfig) -> cv2.VideoCapture:
#     """Try camera_device path first, fall back to camera_index."""
#     if cfg.camera_device:
#         path = f"/dev/v4l/by-id/{cfg.camera_device}"
#         if os.path.exists(path):
#             cap = cv2.VideoCapture(path)
#             if cap.isOpened():
#                 return cap
#         print(f"[camera] Device path not found or failed: {path}, falling back to index {cfg.camera_index}")
#     return cv2.VideoCapture(cfg.camera_index)

def _resolve_camera(cfg: AppConfig) -> cv2.VideoCapture:
    if cfg.camera_device:
        path = f"/dev/v4l/by-id/{cfg.camera_device}"
        if os.path.exists(path):
            cap = cv2.VideoCapture(path)
            if cap.isOpened():
                _configure_cap(cap, cfg)
                return cap
        print(f"[camera] Device path failed, falling back to index {cfg.camera_index}")
    cap = cv2.VideoCapture(cfg.camera_index)
    _configure_cap(cap, cfg)
    return cap

def _configure_cap(cap: cv2.VideoCapture, cfg: AppConfig) -> None:
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, cfg.default_target_fps)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # don't queue stale frames


def _make_webcam_stream(cfg: AppConfig):
    def _predict_webcam(conf_threshold: float):
        print(f"[webcam] Starting stream, conf={conf_threshold}")
        cap = _resolve_camera(cfg)
        print(f"[webcam] Camera opened: {cap.isOpened()}")
        if not cap.isOpened():
            yield None, "❌ Could not open camera"
            return
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    yield None, "❌ Frame read failed"
                    break
                model = _get_model(cfg)
                result = model.predict(source=frame, conf=conf_threshold, imgsz=320, verbose=False)[0]
                im = Image.fromarray(result.plot()[..., ::-1])
                if result.boxes:
                    best = max(result.boxes, key=lambda b: float(b.conf))
                    label = f"Predicted: {model.names[int(best.cls)]} ({float(best.conf):.2%})"
                else:
                    label = "No detection"
                yield im, label
                # time.sleep(1 / cfg.default_target_fps)
        finally:
            cap.release()
    return _predict_webcam


def _predict_video(video_path: str, conf_threshold: float, cfg: AppConfig):
    if video_path is None:
        yield None, "No video provided"
        return
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        yield None, "❌ Could not open video"
        return
    try:
        model = _get_model(cfg)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        frame_skip = max(1, int(fps // cfg.default_target_fps))  # e.g. 30fps video, 6 target = every 5th frame
        frame_idx = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            frame_idx += 1
            if frame_idx % frame_skip != 0:
                continue                          # skip this frame
            result = model.predict(source=frame, conf=conf_threshold, imgsz=640, verbose=False)[0]
            im = Image.fromarray(result.plot()[..., ::-1])
            if result.boxes:
                best = max(result.boxes, key=lambda b: float(b.conf))
                label = f"Predicted: {model.names[int(best.cls)]} ({float(best.conf):.2%})"
            else:
                label = "No detection"
            yield im, label
    finally:
        cap.release()


def _make_video_stream(cfg: AppConfig):
    def _predict_video_inner(video_path: str, conf_threshold: float):
        yield from _predict_video(video_path, conf_threshold, cfg)
    return _predict_video_inner


def build_operating_tab(cfg: AppConfig) -> None:
    with gr.Accordion("Image / Webcam / Video input", open=True):
        gr.Markdown("Test the model directly — upload a still image or run live webcam inference.")
        with gr.Tabs():
            with gr.Tab("Image Classification"):
                with gr.Row():
                    img_input  = gr.Image(type="pil", label="Upload Image")
                    img_output = gr.Image(type="pil", label="Result")
                conf_img  = gr.Slider(0, 1, value=cfg.confidence_threshold, label="Confidence threshold")
                pred_text = gr.Textbox(label="Prediction", elem_classes="big-text")
                gr.Button("Classify").click(
                    fn=lambda img, c: _predict_image(img, c, cfg),
                    inputs=[img_input, conf_img],
                    outputs=[img_output, pred_text],
                )

            with gr.Tab("Live Webcam"):
                # cam_input = gr.Image(sources=["webcam"], streaming=True, type="pil", label="Live Camera")
                cam_output = gr.Image(type="pil", label="Annotated Output")
                cam_text   = gr.Textbox(label="Prediction", elem_classes="big-text")
                conf_cam   = gr.Slider(0, 1, value=cfg.confidence_threshold, label="Confidence threshold")
                with gr.Row():
                    start_btn = gr.Button("▶ Start", variant="primary")
                    stop_btn  = gr.Button("⏹ Stop", variant="stop")

                start_event = start_btn.click(
                    fn=_make_webcam_stream(cfg),
                    inputs=[conf_cam],
                    outputs=[cam_output, cam_text],
                )
                stop_btn.click(fn=None, cancels=[start_event])

            with gr.Tab("Video Upload"):
                video_input  = gr.Video(label="Upload Video")
                vid_output   = gr.Image(type="pil", label="Annotated Frame")
                vid_text     = gr.Textbox(label="Prediction", elem_classes="big-text")
                conf_vid     = gr.Slider(0, 1, value=cfg.confidence_threshold, label="Confidence threshold")
                with gr.Row():
                    vid_start_btn = gr.Button("▶ Analyse", variant="primary")
                    vid_stop_btn  = gr.Button("⏹ Stop", variant="stop")

                vid_event = vid_start_btn.click(
                    fn=_make_video_stream(cfg),
                    inputs=[video_input, conf_vid],
                    outputs=[vid_output, vid_text],
                )
                vid_stop_btn.click(fn=None, cancels=[vid_event])

    gr.Markdown("""
## Operating Guide

Follow these steps to set up and run the RefTrack system from scratch.

---
                
## Guide for an easy setup
### 1 — Start the App
Press the button to turn on the system. The LED will blink to indicate the system is ready and idle.
                
### 2 — Normal Operation
| Action | Result |
|---|---|
| **Short button press** | Turns on and off the system |
| **Swipe RFID card** | Associates the next detections with the scorer desk's ID |
| **LED blinks** | System ready and idle |
| **LED blinks while system is on** | New record detected |
                
### 3 — Using the app
...
                
### 4 — Stopping the App
Press the button. GPIO resources are cleaned up automatically on exit.
                
---
                
## Guide for an expert setup

### 1 — Hardware Wiring

Connect the peripherals to your Raspberry Pi GPIO header:

| Component | RPi Pin | BCM GPIO | Notes |
|---|---|---|---|
| **Push Button** (one leg) | Pin 11 | GPIO 17 | Active-low with internal pull-up |
| **Push Button** (other leg) | Pin 6 | GND | — |
| **LED** (anode via 220 Ω) | Pin 15 | GPIO 22 | Resistor in series to GND |
| **LED** (cathode) | Pin 14 | GND | — |
| **RFID SDA/CS** | Pin 24 | GPIO 8 (CE0) | SPI chip select |
| **RFID SCK** | Pin 23 | GPIO 11 | SPI clock |
| **RFID MOSI** | Pin 19 | GPIO 10 | SPI data out |
| **RFID MISO** | Pin 21 | GPIO 9 | SPI data in |
| **RFID RST** | Pin 22 | GPIO 25 | Reset line |
| **RFID 3.3 V** | Pin 1 | 3V3 | **Not 5 V — will damage the chip** |
| **RFID GND** | Pin 20 | GND | — |

> !!! Double-check voltage levels. The MFRC522 operates at **3.3 V** only !!!.

---

### 2 — Enable SPI on Raspberry Pi

SPI must be enabled for the RFID reader to work.

```bash
sudo raspi-config
# Navigate: Interface Options --> SPI --> Enable --> Finish
sudo reboot
```

Verify SPI is active after reboot:

```bash
ls /dev/spi*
# Expected output: /dev/spidev0.0  /dev/spidev0.1
```

---

### 3 — Install Python Dependencies

```bash
# Create and activate a virtual environment (recommended)
python3 -m venv reftrack-env
source reftrack-env/bin/activate

# Install all required packages
pip install gradio ultralytics opencv-python-headless \\
            mfrc522 rpi-lgpio pandas
```

> On Raspberry Pi OS the GPIO library is rpi-lgpio, not RPi.GPIO.  
> rpi-lgpio is a drop-in replacement with the same import interface.

---

### 4 — Configure Pin Numbers

Open app.py and adjust the pin constants at the top to match your wiring:

```python
BUTTON_PIN = 17   # BCM GPIO for push button
LED_PIN    = 22   # BCM GPIO for LED
```

---

### 5 — Start the App

```bash
source reftrack-env/bin/activate
python app.py
```

The Gradio server starts on 'http://0.0.0.0:7860'.  
Open a browser on any device on the same network and navigate to:

```
http://<raspberry-pi-ip>:7860
```

Find the Pi's IP with:

```bash
hostname -I
```

---

### 6 — Normal Operation

| Action | Result |
|---|---|
| **Short button press** | Turns on and off the system |
| **Swipe RFID card** | Associates the next detections with the scorer desk's ID |
| **LED blinks** | System ready and idle |
| **LED blinks while system is on** | New record detected |

---

### 7 — Stopping the App

Press the button. GPIO resources are cleaned up automatically on exit.

---

### Troubleshooting

| Symptom | Fix |
|---|---|
| 'RuntimeError: Not running on RPi' | App is in **stub mode** — hardware not needed for UI testing |
| RFID not detected | Check SPI enabled ('/dev/spidev0.0' exists), check wiring voltages |
| Button not responding | Verify 'GPIO.PUD_UP' pull-up; check GND connection |
| LED always off | Check resistor value (220 Ω), verify BCM pin number in 'app.py' |
| Gradio not accessible | Check firewall; try 'ping <pi-ip>' from your browser machine |
""")