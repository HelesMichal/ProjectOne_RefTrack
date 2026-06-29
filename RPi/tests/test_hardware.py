from __future__ import annotations

import sys
from pathlib import Path


_RPI_ROOT = Path(__file__).resolve().parents[1]
if str(_RPI_ROOT) not in sys.path:
    sys.path.insert(0, str(_RPI_ROOT))

import time
from hardware.led import LedService
from hardware.button import ButtonService
from hardware.rfid import RfidService


class SystemOrchestrator:
    HOLD_SECONDS = 2.0

    def __init__(self, button: ButtonService, led: LedService, rfid: RfidService) -> None:
        self.button = button
        self.led = led
        self.rfid = rfid
        self._action_completed = False

    def _on_button_press(self) -> None:
        print("Button pressed")
        self._action_completed = False
        if not self.led.is_on():
            self.led.turn_on()

    def _on_button_holding(self, duration: float) -> None:
        # Check while the button is being held down
        if self.led.is_on() and duration >= self.HOLD_SECONDS and not self._action_completed:
            print(f"Button held for {duration:.2f}s -> Triggering Turn Off!")
            self.led.turn_off()
            self._action_completed = True  # Prevents repeatedly calling turn_off

    def _on_button_release(self, duration: float) -> None:
        print(f"Button released after {duration:.2f}s")
        self._action_completed = False

    def _on_rfid_scanned(self, tag_id: int, text: str) -> None:
        print(f"\n[RFID Scanned] ID: {tag_id} | Data: {text.strip()}")

    def start(self) -> None:
        print("System starting...")
        print(f"Control: Button (GPIO {self.button.pin}) -> Press = LED ON, Hold {self.HOLD_SECONDS}s = LED OFF")
        print("Control: RFID Reader active. Scan badge anytime.\n")

        # Start background workers
        self.button.start_monitoring(
            on_press=self._on_button_press,
            on_release=self._on_button_release,
            on_holding=self._on_button_holding
        )
        self.rfid.start_scanning(on_card_read=self._on_rfid_scanned)

        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nShutting down cleanly...")
        finally:
            self.shutdown()

    def shutdown(self) -> None:
        self.button.stop_monitoring()
        self.rfid.stop_scanning()
        self.led.cleanup()
        print("System stopped.")


def main() -> None:
    button = ButtonService(pin=3, debounce_seconds=0.05)
    led = LedService(pin=22)
    rfid = RfidService()

    orchestrator = SystemOrchestrator(button, led, rfid)
    orchestrator.start()


if __name__ == "__main__":
    main()