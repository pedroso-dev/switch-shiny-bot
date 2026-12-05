from collections.abc import Callable
import logging
import time
from typing import Any

import serial

from src.core.models import Button
from src.core.ports import ControllerPort

logger = logging.getLogger(__name__)


class PicoSerialControllerAdapter(ControllerPort):
    """Hardware controller adapter communicating with Raspberry Pi Pico over UART."""

    def __init__(
        self,
        port: str = "COM5",
        baud_rate: int = 115200,
        timeout: float = 1.0,
        serial_factory: Callable[..., Any] = serial.Serial,
    ) -> None:
        self._port = port
        self._baud_rate = baud_rate
        self._timeout = timeout
        self._serial_factory = serial_factory
        self._serial: Any | None = None

    def connect(self) -> None:
        if self._serial is not None and getattr(self._serial, "is_open", True):
            return

        conn = self._serial_factory(self._port, self._baud_rate, timeout=self._timeout)
        time.sleep(0.2)
        conn.write(b"\n")
        time.sleep(0.1)
        conn.reset_input_buffer()

        raw_reply = ""
        for _ in range(3):
            conn.write(b"PING\n")
            raw_reply = conn.readline().decode("utf-8", errors="ignore").strip()
            if raw_reply == "PONG":
                break
            time.sleep(0.05)
            conn.reset_input_buffer()

        if raw_reply != "PONG":
            conn.close()
            raise RuntimeError(
                f"Failed handshake with Raspberry Pi Pico on {self._port}: expected 'PONG', got {raw_reply!r}."
            )

        self._serial = conn
        self.release_all()
        logger.info("[PicoSerialController] Connected on %s (%d baud)", self._port, self._baud_rate)

    def press(self, button: Button, duration_ms: int = 80, wait_after_ms: int = 100) -> None:
        self._send_command(
            f"PRESS {button.value} {int(duration_ms)}",
            extra_timeout_s=max(0.0, duration_ms / 1000.0),
        )
        if wait_after_ms > 0:
            time.sleep(wait_after_ms / 1000.0)

    def hold(self, button: Button) -> None:
        self._send_command(f"HOLD {button.value}")

    def release(self, button: Button) -> None:
        self._send_command(f"RELEASE {button.value}")

    def release_all(self) -> None:
        self._send_command("RELEASE_ALL")

    def disconnect(self) -> None:
        if self._serial is not None:
            try:
                self._serial.close()
            finally:
                self._serial = None
                logger.info("[PicoSerialController] Disconnected from %s", self._port)

    def _send_command(self, command: str, extra_timeout_s: float = 0.0) -> None:
        conn = self._ensure_connected()
        previous_timeout = getattr(conn, "timeout", self._timeout)
        required_timeout = self._timeout + extra_timeout_s

        if hasattr(conn, "timeout") and required_timeout > previous_timeout:
            conn.timeout = required_timeout

        try:
            conn.write(f"{command}\n".encode("ascii"))
            reply = conn.readline().decode("utf-8", errors="ignore").strip()
        finally:
            if hasattr(conn, "timeout") and required_timeout > previous_timeout:
                conn.timeout = previous_timeout

        if reply != "OK":
            raise RuntimeError(
                f"Unexpected response from Pico for command '{command}': {reply!r}."
            )

    def _ensure_connected(self) -> Any:
        if self._serial is None or not getattr(self._serial, "is_open", True):
            raise RuntimeError("PicoSerialController is not connected.")
        return self._serial