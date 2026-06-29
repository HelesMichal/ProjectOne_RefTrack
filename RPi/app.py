"""
app.py — Full 5-tab RefTrack dashboard (port 7860, myproject.service).
"""
from __future__ import annotations

import argparse
import atexit

from config import AppConfig

DEFAULT_BUTTON_PIN = 17
DEFAULT_LED_PIN    = 22
DEFAULT_HOST       = "0.0.0.0"
DEFAULT_PORT       = 7860


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="RefTrack Hardware Dashboard")
    p.add_argument("--host",       default=DEFAULT_HOST)
    p.add_argument("--port",       type=int, default=DEFAULT_PORT)
    p.add_argument("--button-pin", type=int, default=DEFAULT_BUTTON_PIN,
                   help="BCM GPIO pin for push button (default: 17)")
    p.add_argument("--led-pin",    type=int, default=DEFAULT_LED_PIN,
                   help="BCM GPIO pin for LED (default: 22)")
    return p.parse_args()


def main() -> None:
    args = parse_args()

    import threading
    import time
    from hardware.button import ButtonService
    from hardware.led import LedService
    from hardware.rfid import RfidService
    from ui.dashboard import build_dashboard, _THEME, _CSS_BASE
    from ui.state import AppState

    # ── Hardware ──────────────────────────────────────────────────────────
    button = ButtonService(pin=args.button_pin)
    led    = LedService(pin=args.led_pin)
    rfid   = RfidService(force_stub=True)

    stub_summary = []
    if button._stub_mode: stub_summary.append("button")
    if led._stub_mode:    stub_summary.append("LED")
    if rfid.is_stub():    stub_summary.append("RFID")
    if stub_summary:
        print(f"[app] Stub mode active for: {', '.join(stub_summary)}")
    else:
        print("[app] All hardware detected — running in LIVE mode")

    # ── Startup blink ─────────────────────────────────────────────────────
    _boot_done = threading.Event()

    def _startup_blink() -> None:
        while not _boot_done.is_set():
            led.turn_on();  time.sleep(0.3)
            led.turn_off(); time.sleep(0.3)

    threading.Thread(target=_startup_blink, daemon=True).start()

    # ── Shared state ──────────────────────────────────────────────────────
    cfg   = AppConfig()
    state = AppState(cfg=cfg)

    # ── Cleanup ───────────────────────────────────────────────────────────
    def _cleanup():
        print("[app] Cleaning up hardware...")
        button.stop_monitoring()
        led.turn_off()
        led.cleanup()

    atexit.register(_cleanup)

    # ── Build & launch ────────────────────────────────────────────────────
    demo = build_dashboard(button, led, rfid, state, cfg=cfg)

    _boot_done.set()
    led.turn_off()

    print(f"[app] Starting Gradio on http://{args.host}:{args.port}")
    demo.queue().launch(
        server_name=args.host,
        server_port=args.port,
        show_error=True,
        theme=_THEME,
        css=_CSS_BASE,
        # share=True,
    )


if __name__ == "__main__":
    main()
