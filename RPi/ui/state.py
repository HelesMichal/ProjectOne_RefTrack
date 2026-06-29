"""
AppState — thread-safe shared state passed to all UI pages.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any

from config import AppConfig


@dataclass
class HardwareEvent:
    kind: str          # "button_press" | "button_release" | "rfid_scan" | "led_on" | "led_off"
    detail: str
    timestamp: str


@dataclass
class DetectionRecord:
    timestamp: str
    gesture: str
    confidence: float
    referee_id: str
    source: str        # "camera" | "upload" | "stub"


class AppState:
    def __init__(self, cfg: AppConfig) -> None:
        self._lock = threading.Lock()
        self._hw_events: list[HardwareEvent] = []
        self._detections: list[DetectionRecord] = []
        self._max_events = cfg.max_hw_events
        self._max_detections = cfg.max_detections
        # in ui/state.py
        self.last_rfid_uid: str = ""
        self.last_rfid_updated: bool = False
        self._rfid_seq: int = 0          # increments on every scan
        self._debug_seq: int = 0         # last seq seen by debug page
        self._match_seq: int = 0         # last seq seen by match console

    # ------------------------------------------------------------------
    # Hardware events
    # ------------------------------------------------------------------

    def add_hw_event(self, kind: str, detail: str) -> None:
        ts = time.strftime("%H:%M:%S")
        with self._lock:
            self._hw_events.insert(0, HardwareEvent(kind, detail, ts))
            self._hw_events = self._hw_events[: self._max_events]

    def get_hw_events(self) -> list[HardwareEvent]:
        with self._lock:
            return list(self._hw_events)

    # ------------------------------------------------------------------
    # Detection records
    # ------------------------------------------------------------------

    def add_detection(
        self,
        gesture: str,
        confidence: float,
        referee_id: str = "—",
        source: str = "camera",
    ) -> None:
        ts = time.strftime("%H:%M:%S")
        with self._lock:
            self._detections.insert(0, DetectionRecord(ts, gesture, confidence, referee_id, source))
            self._detections = self._detections[: self._max_detections]

    def get_detections(self) -> list[DetectionRecord]:
        with self._lock:
            return list(self._detections)

    def detections_as_rows(self) -> list[list[Any]]:
        with self._lock:
            return [
                [r.timestamp, r.gesture, f"{r.confidence * 100:.1f}%", r.referee_id, r.source]
                for r in self._detections
            ]
        

    def set_rfid_scan(self, uid: str) -> None:
        self.last_rfid_uid = uid
        self._rfid_seq += 1

    def consume_rfid_debug(self) -> str | None:
        """Returns uid if there's a new scan the debug page hasn't seen, else None."""
        if self._debug_seq < self._rfid_seq:
            self._debug_seq = self._rfid_seq
            return self.last_rfid_uid
        return None

    def consume_rfid_match(self) -> str | None:
        """Returns uid if there's a new scan the match console hasn't seen, else None."""
        if self._match_seq < self._rfid_seq:
            self._match_seq = self._rfid_seq
            return self.last_rfid_uid
        return None