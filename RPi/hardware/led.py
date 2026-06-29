"""
LedService — real RPi GPIO output with stub fallback for dev machines.
"""
from __future__ import annotations

import threading


def _try_import_gpio():
    try:
        from RPi import GPIO
        return GPIO
    except ImportError:
        return None


GPIO = _try_import_gpio()


class LedService:
    def __init__(self, pin: int) -> None:
        self.pin = pin
        self._lock = threading.Lock()
        self._state = False
        self._stub_mode = GPIO is None

        if not self._stub_mode:
            GPIO.setwarnings(False)
            GPIO.setmode(GPIO.BCM)
            try:
                GPIO.setup(self.pin, GPIO.OUT)
                GPIO.output(self.pin, GPIO.LOW)
            except Exception as e:
                print(f"[led] GPIO setup failed ({e}), falling back to stub mode")
                self._stub_mode = True

    def turn_on(self) -> None:
        with self._lock:
            self._state = True
            if not self._stub_mode:
                GPIO.output(self.pin, GPIO.HIGH)

    def turn_off(self) -> None:
        with self._lock:
            self._state = False
            if not self._stub_mode:
                GPIO.output(self.pin, GPIO.LOW)

    def toggle(self) -> bool:
        """Toggle and return the new state."""
        with self._lock:
            self._state = not self._state
            if not self._stub_mode:
                GPIO.output(self.pin, GPIO.HIGH if self._state else GPIO.LOW)
            return self._state

    def is_on(self) -> bool:
        with self._lock:
            return self._state

    def cleanup(self) -> None:
        if not self._stub_mode:
            try:
                GPIO.cleanup(self.pin)
            except RuntimeError:
                pass