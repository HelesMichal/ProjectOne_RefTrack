from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AppConfig:
    # ── Gradio server ─────────────────────────────────────────────────────
    gradio_host: str = "0.0.0.0"
    gradio_port: int = 7860

    # ── Camera ────────────────────────────────────────────────────────────
    # USB camera: run `python list_cameras.py` on the Pi, then paste here.
    # Substring match works (e.g. "usb-OmniVision"). Leave empty to use camera_index.
    camera_device: str = "usb-DHZJ-221216-ZW_LKZC-4K-AF_01.00.00-video-index0"
    camera_index: int = 8           # fallback when camera_device is ""
    csi_buffer_resolution: str = "1280x720"
    # Picamera2 "RGB888" buffers are often BGR-ordered; set False if colors look wrong.
    csi_bgr_to_rgb: bool = True
    default_resolution: str = "640x480"
    default_mode: str = "off"
    default_target_fps: float = 15.0
    max_target_fps: float = 20.0

    # ── AI model ──────────────────────────────────────────────────────────────
    model_path: str = "ai/best.pt"         # path to YOLO weights
    confidence_threshold: float = 0.25    # default inference confidence

    # ── Startup ───────────────────────────────────────────────────────────
    startup_ip_seconds: float = 8.0

    # ── RefTrack hardware dashboard ───────────────────────────────────────
    reftrack_button_pin: int = 'J2'   # BCM GPIO — push button (active-low, internal pull-up)
    reftrack_button_debounce_ms: float = 0.05   # seconds passed to ButtonService
    reftrack_led_pin: int = 22      # BCM GPIO — LED (via 220 Ω resistor to GND)
    rfid_scan_rate_limit_s: float = 2.5         # minimum seconds between RFID reads
    rfid_stub_interval_min_s: float = 8.0       # stub mode: min seconds between fake scans
    rfid_stub_interval_max_s: float = 15.0      # stub mode: max seconds between fake scans

    # ── History limits ────────────────────────────────────────────────────
    max_hw_events: int = 100        # hardware event log entries kept in memory
    max_detections: int = 500       # detection records kept in memory
    data_refresh_interval_s: float = 2.0        # Data tab auto-refresh period
    debug_log_refresh_interval_s: float = 1.0   # Debug tab event log refresh period
    debug_poll_interval_s: float = 0.5          # Button / RFID display poll period
    gpio_timer_interval_s: float = 0.15         # GPIO hold-tracker loop sleep
