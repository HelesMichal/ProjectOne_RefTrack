"""
Debugging page — test button, LED, RFID individually and together.
"""
from __future__ import annotations

import os
import time
from typing import Any

import gradio as gr
import requests

from config import AppConfig
from hardware.button import ButtonService
from hardware.led import LedService
from hardware.rfid import RfidService
from ui.state import AppState

API = "http://192.168.168.167:8000"


def _get(endpoint: str):
    try:
        r = requests.get(f"{API}/{endpoint}", timeout=4)
        r.raise_for_status()
        return r.json(), None
    except Exception as e:
        return None, str(e)


def build_debug_tab(
    # button: ButtonService,
    led: LedService,
    rfid: RfidService,
    state: AppState,
    cfg: AppConfig,
) -> None:

    # Global tracking variables for background threads to safely communicate with Gradio
    _last_rfid: dict = {"text": "—", "result": "Waiting for scan...", "updated": False}

    def _hw_log() -> list[list[Any]]:
        return [[e.timestamp, e.kind, e.detail] for e in state.get_hw_events()]

    def _safe_ensure_led(action_type: str):
        """
        Enforces explicit pin assignments right before firing hardware calls.
        This overrides any global mode resets caused by other SPI/GPIO libraries.
        """
        if not led._stub_mode:
            try:
                from RPi import GPIO
                GPIO.setwarnings(False)
                GPIO.setmode(GPIO.BCM)
                GPIO.setup(led.pin, GPIO.OUT)
            except Exception:
                pass
        
        if action_type == "on":
            led.turn_on()
        elif action_type == "off":
            led.turn_off()
        elif action_type == "toggle":
            led.toggle()

    def _led_label() -> str:
        return "LED is ON" if led.is_on() else "LED is OFF"

    # ── Header ────────────────────────────────────────────────────────────
    gr.Markdown(f"""
## Hardware Debugging

Verify each component works correctly. All events are logged below.

| Peripheral | Pin (BCM) | Mode |
|---|---|---|
| LED | GPIO {cfg.reftrack_led_pin} | {"✅ LIVE" if not led._stub_mode else "❌ STUB"} |
| RFID (MFRC522) | SPI / CE0 | {"✅ LIVE" if not rfid.is_stub() else "❌ STUB"} |
""")
    

    # ── LED test ──────────────────────────────────────────────────────────
    with gr.Group():
        gr.Markdown(f"""
### LED — GPIO {cfg.reftrack_led_pin}

**Expected behaviour:**
- Blinks on system startup
- Blinks every time a new detection record is added
""")
        with gr.Row():
            with gr.Column():
                led_status  = gr.Textbox(label="Current state", value=_led_label(), interactive=False, scale=2)
            with gr.Column():
                led_on_btn  = gr.Button("Turn ON", variant="primary",   scale=2)
                led_off_btn = gr.Button("Turn OFF", variant="secondary", scale=2)
        led_blink_btn = gr.Button("Simulate startup blink sequence", variant="primary")
        led_blink_btn2 = gr.Button("Simulate new-record blink",      variant="secondary")
        led_result = gr.Textbox(label="Result", value="", interactive=False)
        if led._stub_mode:
            gr.Markdown("> ❌ LED is in stub mode — no physical GPIO output.")



    # ── RFID test ─────────────────────────────────────────────────────────
    with gr.Group():
        gr.Markdown("""                   
### RFID Reader — SPI / CE0

**Expected behaviour:** scanned badge UID is checked against authenticated_users in the database.  
- ✅ UID found → access granted  
- ❌ UID not found → access denied
""")
        rfid_last   = gr.Textbox(label="Last scanned UID", value="—", interactive=False, scale=2)
        rfid_test_uid = gr.Textbox(
            label="Manual UID to test (paste a badge UID here)",
            placeholder="e.g. A1B2C3D4",
            scale=3,
        )
        rfid_test_btn = gr.Button("Test this UID", variant="primary", scale=1)
        rfid_result = gr.Textbox(label="Access result", value="Waiting for scan...", interactive=False)

    gr.Markdown("### Authenticated Users in database")
    rfid_users_df = gr.Dataframe(
        headers=["ID", "Badge UID", "User Name"],
        datatype=["str", "str", "str"],
        value=[], interactive=False, wrap=True,
    )
    rfid_reload_btn = gr.Button("↻ Reload users from DB", variant="secondary")

    if rfid.is_stub():
        gr.Markdown("> ❌ RFID is in stub mode — no MFRC522 detected.")


    # ── Event log ─────────────────────────────────────────────────────────
    gr.Markdown("### Hardware Event Log")
    with gr.Row():
        log_refresh = gr.Button("Refresh", variant="secondary", scale=2)
        log_clear   = gr.Button("Clear",   variant="stop",      scale=2)
    event_log = gr.Dataframe(
        headers=["Time", "Event", "Detail"],
        datatype=["str", "str", "str"],
        value=[], interactive=False, wrap=True,
        label="Events", row_count=(8, "dynamic"),
    )


    # ── Core Business Logic Helpers ──────────────────────────────────────────
    def _load_users():
        data, err = _get("authenticated_users")
        if err or not data:
            return [], f"❌ {err or 'No users found.'}"
        rows = [[str(u["id"]), u["badge_uid"], u["user_name"]] for u in data]
        return rows, None


    def _check_uid(uid: str, log_hardware: bool = True) -> str:
        uid = uid.strip().upper()
        if not uid:
            return "No UID provided."
        
        data, err = _get("authenticated_users")
        if err:
            return f"❌ DB error: {err}"
            
        for user in (data or []):
            if user["badge_uid"].strip().upper() == uid:
                if log_hardware:
                    state.add_hw_event("rfid_access_granted", f"UID {uid} → {user['user_name']} — ACCESS GRANTED")
                return f"✅ Access GRANTED — {user['user_name']} (UID: {uid})"
                
        if log_hardware:
            state.add_hw_event("rfid_access_denied", f"UID {uid} — ACCESS DENIED")
        return f"❌ Access DENIED — UID {uid} not found in database."

    def _trigger_led_feedback(granted: bool):
        """Flashes physical LED safely resetting pin registrations dynamically."""
        if granted:
            for _ in range(2):  # 2 quick blinks
                _safe_ensure_led("on")
                time.sleep(0.15)
                _safe_ensure_led("off")
                time.sleep(0.15)
        else:
            _safe_ensure_led("on")  # 1 long solid hold
            time.sleep(0.8)
            _safe_ensure_led("off")


    # ── LED handlers & UI Binding updates ────────────────────────────────────
    def on_led_on():
        _safe_ensure_led("on")
        state.add_hw_event("led_on", f"LED (GPIO {cfg.reftrack_led_pin}) turned ON manually")
        return gr.Textbox(value="LED is ON"), "LED turned ON.", _hw_log()

    def on_led_off():
        _safe_ensure_led("off")
        state.add_hw_event("led_off", f"LED (GPIO {cfg.reftrack_led_pin}) turned OFF manually")
        return gr.Textbox(value="LED is OFF"), "LED turned OFF.", _hw_log()

    def on_led_startup_blink():
        state.add_hw_event("led_blink", "Startup blink sequence initiated (3 blinks)")
        for _ in range(3):
            _safe_ensure_led("on")
            time.sleep(0.3)
            _safe_ensure_led("off")
            time.sleep(0.3)
        return gr.Textbox(value=_led_label()), "✅ Startup blink done — LED blinked 3 times.", _hw_log()

    def on_led_record_blink():
        state.add_hw_event("led_blink", "New-record blink initiated (1 short blink)")
        _safe_ensure_led("on")
        time.sleep(0.15)
        _safe_ensure_led("off")
        return gr.Textbox(value=_led_label()), "✅ New-record blink done.", _hw_log()

    led_on_btn.click(on_led_on,            None, [led_status, led_result, event_log], show_progress="hidden")
    led_off_btn.click(on_led_off,          None, [led_status, led_result, event_log], show_progress="hidden")
    led_blink_btn.click(on_led_startup_blink,  None, [led_status, led_result, event_log], show_progress="hidden")
    led_blink_btn2.click(on_led_record_blink,  None, [led_status, led_result, event_log], show_progress="hidden")

    # ── Live RFID Background Reader Thread Loop ─────────────────────────────
    # def _on_rfid_read(tag_id: int, text: str):
    #     uid = text.strip().upper() if text else str(tag_id)
    #     result_msg = _check_uid(uid, log_hardware=True)
        
    #     _last_rfid["text"] = uid
    #     _last_rfid["result"] = result_msg
    #     _last_rfid["updated"] = True
    #     state.last_rfid_uid = uid  # ← add this line
        
    #     _trigger_led_feedback(granted="✅" in result_msg)

    # try:
    #     rfid.start_scanning(_on_rfid_read)
    # except Exception:
    #     pass

    def test_manual_uid(uid: str):
        result = _check_uid(uid, log_hardware=True)
        _trigger_led_feedback(granted="✅" in result)
        return uid.strip().upper(), result, _hw_log()

    def reload_users():
        rows, _ = _load_users()
        return rows

    rfid_test_btn.click(test_manual_uid, [rfid_test_uid], [rfid_last, rfid_result, event_log], show_progress="hidden")
    rfid_reload_btn.click(reload_users, None, [rfid_users_df], show_progress="hidden")


    # ── Real-time UI Poll Watchdogs ──────────────────────────────────────────
    def check_background_scans_and_buttons():
        current_uid = _last_rfid["text"]
        current_res = _last_rfid["result"]

        uid = state.consume_rfid_debug()
        if uid:
            result_msg = _check_uid(uid, log_hardware=True)
            _last_rfid["text"] = uid
            _last_rfid["result"] = result_msg
            _trigger_led_feedback(granted="✅" in result_msg)
            current_uid = uid
            current_res = result_msg

        return current_uid, current_res, _led_label(), _hw_log()
        

    hardware_watcher = gr.Timer(value=0.2, active=True)
    hardware_watcher.tick(
        check_background_scans_and_buttons, 
        None, 
        [rfid_last, rfid_result, led_status, event_log], 
        show_progress="hidden"
    )

    # Load users on initial tab mounting sequence
    initial_rows, _ = _load_users()
    rfid_users_df.value = initial_rows


    # ── Event log controls ────────────────────────────────────────────────
    def clear_log():
        with state._lock:
            state._hw_events.clear()
        return []

    log_refresh.click(lambda: _hw_log(), None, event_log, show_progress="hidden")
    log_clear.click(clear_log, None, event_log, show_progress="hidden")