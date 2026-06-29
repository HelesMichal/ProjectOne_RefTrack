"""
RfidService — real MFRC522 reader with reconnect logic.
"""
from __future__ import annotations

import random
import threading
import time
from typing import Callable


def _try_import_reader():
    try:
        from mfrc522 import SimpleMFRC522
        return SimpleMFRC522()
    except Exception:
        return None


class RfidService:
    def __init__(self,
        scan_rate_limit_s: float = 1.0,
        stub_interval_min_s: float = 8.0,
        stub_interval_max_s: float = 15.0,
        force_stub: bool = False) -> None:
        self._reader = None if force_stub else _try_import_reader()
        self._stub_mode = self._reader is None
        self._scan_rate_limit_s = scan_rate_limit_s
        self._stub_interval_min_s = stub_interval_min_s
        self._stub_interval_max_s = stub_interval_max_s
        self._running = False
        self._thread: threading.Thread | None = None
        self._callback_holder: list = [None]

    def start_scanning(self, on_card_read: Callable[[int, str], None]) -> None:
        self._callback_holder[0] = on_card_read  # swap callback
        if self._running:
            return  # thread already running, just swapped the callback
        self._running = True
        # Always use the real scan loop — it retries reconnecting if the reader
        # wasn't available at startup (e.g. SPI not ready) so we never fall back
        # to injecting fake stub cards.
        self._thread = threading.Thread(target=self._real_scan_loop, daemon=True)
        self._thread.start()

    def stop_scanning(self) -> None:
        self._callback_holder[0] = None  # disable callback without killing thread

    def is_stub(self) -> bool:
        return self._stub_mode

    def simulate_scan(self, on_card_read: Callable[[int, str], None]) -> None:
        """Manually trigger a fake scan — only called from debug UI, never auto-fired."""
        _STUB_CARDS = [
            (123456789, "Referee A"),
            (987654321, "Referee B"),
            (555000111, "Admin Card"),
        ]
        card = random.choice(_STUB_CARDS)
        threading.Thread(target=lambda: on_card_read(*card), daemon=True).start()

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _real_scan_loop(self) -> None:
        last_tag_id = None
        last_read_time = 0.0

        while self._running:
            # If the reader isn't available (failed at init or lost mid-session),
            # keep trying to reinitialize every 3 seconds instead of giving up.
            if self._reader is None:
                new_reader = _try_import_reader()
                if new_reader is not None:
                    self._reader = new_reader
                    self._stub_mode = False
                    print("[RFID] Reader reconnected successfully")
                else:
                    print("[RFID] Reader not available — retrying in 3 s...")
                    time.sleep(3.0)
                    continue

            try:
                tag_id, text = self._reader.read()
                now = time.time()

                # Ignore same card within cooldown window
                if tag_id == last_tag_id and (now - last_read_time) < self._scan_rate_limit_s:
                    time.sleep(0.1)
                    continue

                last_tag_id = tag_id
                last_read_time = now

                cb = self._callback_holder[0]
                if self._running and cb:
                    cb(tag_id, (text or "").strip())

                time.sleep(self._scan_rate_limit_s)
            except Exception as e:
                print(f"[RFID] Read error: {e} — reinitializing reader")
                # Discard the broken reader instance; next loop iteration will
                # call _try_import_reader() to get a fresh one.
                self._reader = None
                time.sleep(0.5)

    def _stub_scan_loop(self) -> None:
        """Legacy stub loop — kept for reference but never auto-started."""
        _STUB_CARDS = [
            (123456789, "Referee A"),
            (987654321, "Referee B"),
            (555000111, "Admin Card"),
        ]
        while self._running:
            time.sleep(random.uniform(self._stub_interval_min_s, self._stub_interval_max_s))
            cb = self._callback_holder[0]
            if self._running and cb:
                cb(*random.choice(_STUB_CARDS))
