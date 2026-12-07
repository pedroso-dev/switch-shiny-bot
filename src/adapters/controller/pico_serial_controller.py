from collections.abc import Callable
import logging
import time
from typing import Any

import serial
from serial.tools import list_ports

from src.core.models import Button
from src.core.ports import ControllerPort

logger = logging.getLogger(__name__)

CP2102_VID = 0x10C4
CP2102_PID = 0xEA60


class PicoSerialControllerAdapter(ControllerPort):
    """Hardware controller adapter communicating with Raspberry Pi Pico over UART."""

    def __init__(
        self,
        port: str = "auto",
        baud_rate: int = 115200,
        timeout: float = 1.0,
        serial_factory: Callable[..., Any] = serial.Serial,
    ) -> None:
        self._port = port
        self._baud_rate = baud_rate
        self._timeout = timeout
        self._serial_factory = serial_factory
        self._serial: Any | None = None
        self._active_port: str | None = None

    def _discover_cp2102_ports(self) -> list[str]:
        exact_matches: list[str] = []
        name_matches: list[str] = []

        for info in list_ports.comports():
            desc = f"{info.description or ''} {info.manufacturer or ''}".lower()
            if info.vid == CP2102_VID and info.pid == CP2102_PID:
                exact_matches.append(info.device)
            elif "cp210" in desc or "silicon labs" in desc:
                name_matches.append(info.device)

        return exact_matches + [p for p in name_matches if p not in exact_matches]

    def _try_handshake(self, port_name: str) -> Any:
        conn = self._serial_factory(port_name, self._baud_rate, timeout=self._timeout)
        time.sleep(0.2)
        conn.write(b"\n")
        time.sleep(0.1)
        conn.reset_input_buffer()

        raw_reply = ""
        for _ in range(3):
            conn.write(b"PING\n")
            raw_reply = conn.readline().decode("utf-8", errors="ignore").strip()
            if raw_reply == "PONG":
                return conn
            time.sleep(0.05)
            conn.reset_input_buffer()

        conn.close()
        raise RuntimeError(
            f"Failed handshake with Raspberry Pi Pico on {port_name}: expected 'PONG', got {raw_reply!r}."
        )

    def connect(self) -> None:
        if self._serial is not None and getattr(self._serial, "is_open", True):
            return

        candidates: list[str] = []
        if self._port.strip().lower() == "auto":
            candidates = self._discover_cp2102_ports()
            if not candidates:
                raise RuntimeError("Nenhum conversor CP2102 encontrado nas portas seriais.")
        else:
            candidates = [self._port]
            if self._serial_factory is serial.Serial:
                for discovered in self._discover_cp2102_ports():
                    if discovered not in candidates:
                        candidates.append(discovered)

        last_error: Exception | None = None
        for candidate in candidates:
            try:
                conn = self._try_handshake(candidate)
                self._serial = conn
                self._active_port = candidate
                self.release_all()
                logger.info("[PicoSerialController] Connected on %s (%d baud)", candidate, self._baud_rate)
                return
            except Exception as exc:
                last_error = exc
                if self._port.strip().lower() != "auto" and candidate == self._port and len(candidates) > 1:
                    logger.warning(
                        "[PicoSerialController] Porta '%s' indisponível (%s). Tentando autodeteção do CP2102...",
                        candidate,
                        exc,
                    )

        assert last_error is not None
        raise last_error