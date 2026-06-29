"""
ButtonService — Optimized specifically for active-low button modules on GPIO 3.
"""
from __future__ import annotations

import threading
import time
from typing import Callable


def _try_import_gpio():
    try:
        from RPi import GPIO
        return GPIO
    except ImportError:
        return None


GPIO = _try_import_gpio()


class ButtonService:
    """
    Monitors a GPIO active push-button module (GND, VCC, OUT) on GPIO 3.
    """

    def __init__(self, pin: int, debounce_seconds: float = 0.05) -> None:
        self.pin = pin
        self.debounce_ms = int(debounce_seconds * 1000)
        self._running = False
        self._press_time: float | None = None
        self._lock = threading.Lock()

        self.on_press_callback: Callable[[], None] | None = None
        self.on_release_callback: Callable[[float], None] | None = None
        self.on_holding_callback: Callable[[float], None] | None = None

        self._stub_mode = GPIO is None
        if not self._stub_mode:
            GPIO.setwarnings(False)
            GPIO.setmode(GPIO.BCM)
            try:
                GPIO.cleanup(self.pin)
            except:
                pass
            try:
                GPIO.setup(self.pin, GPIO.IN)
            except Exception as e:
                print(f"[button] GPIO setup failed ({e}), falling back to stub mode")
                self._stub_mode = True

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start_monitoring(
        self,
        on_press: Callable[[], None],
        on_release: Callable[[float], None],
        on_holding: Callable[[float], None],
    ) -> None:
        if self._running:
            return
        self._running = True
        self.on_press_callback = on_press
        self.on_release_callback = on_release
        self.on_holding_callback = on_holding

        if not self._stub_mode:
            # Fix: Listen strictly to the FALLING edge (when the button module pulls to GND).
            # This completely bypasses the unstable bouncing issues on the I2C line.
            GPIO.add_event_detect(
                self.pin,
                GPIO.FALLING,
                callback=self._gpio_press_handler,
                bouncetime=self.debounce_ms,
            )
        
        # This loop now handles tracking both holding state AND release detection reliably.
        self._thread = threading.Thread(target=self._button_state_worker, daemon=True)
        self._thread.start()

    def simulate_press(self) -> None:
        """Trigger a synthetic press+release (stub / debug use)."""
        now = time.monotonic()
        with self._lock:
            self._press_time = now
        if self.on_press_callback:
            self.on_press_callback()
        time.sleep(0.15)
        with self._lock:
            duration = time.monotonic() - (self._press_time or now)
            self._press_time = None
        if self.on_release_callback:
            self.on_release_callback(duration)

    def stop_monitoring(self) -> None:
        self._running = False
        if not self._stub_mode:
            try:
                GPIO.remove_event_detect(self.pin)
            except Exception:
                pass
        self.cleanup()

    def cleanup(self) -> None:
        if not self._stub_mode:
            try:
                GPIO.cleanup(self.pin)
            except RuntimeError:
                pass

    # ------------------------------------------------------------------
    # Internal Handlers
    # ------------------------------------------------------------------

    def _gpio_press_handler(self, channel: int) -> None:
        """Fires immediately when the physical button drops the line to LOW."""
        now = time.monotonic()
        with self._lock:
            if self._press_time is None:
                self._press_time = now
                if self.on_press_callback:
                    threading.Thread(target=self.on_press_callback, daemon=True).start()

    def _button_state_worker(self) -> None:
        """
        Background worker thread that manages hold updates and calculates 
        precise physical release transitions by sampling the hardware pin.
        """
        while self._running:
            if self._stub_mode:
                time.sleep(0.05)
                continue

            # Read the absolute current state of the hardware pin
            raw_state = GPIO.input(self.pin)
            now = time.monotonic()

            with self._lock:
                if self._press_time is not None:
                    if raw_state == GPIO.LOW:
                        # The button is physically still being held down
                        if self.on_holding_callback:
                            duration = now - self._press_time
                            threading.Thread(target=self.on_holding_callback, args=(duration,), daemon=True).start()
                    else:
                        # The button pin has returned to HIGH, meaning it was released!
                        duration = now - self._press_time
                        self._press_time = None
                        if self.on_release_callback:
                            threading.Thread(target=self.on_release_callback, args=(duration,), daemon=True).start()

            time.sleep(0.05)