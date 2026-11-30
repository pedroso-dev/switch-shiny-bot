import logging
import time
from src.core.models import Button
from src.core.ports import ControllerPort

logger = logging.getLogger(__name__)


class MockControllerAdapter(ControllerPort):
    """Simulated controller for dry-run execution and automated testing."""

    def __init__(self, real_time_delays: bool = False) -> None:
        self._real_time_delays = real_time_delays
        self.connected = False
        self.held_buttons: set[Button] = set()
        self.action_log: list[str] = []

    def connect(self) -> None:
        self.connected = True
        self.action_log.append("CONNECT")
        logger.info("[MockController] Connected")

    def press(self, button: Button, duration_ms: int = 80, wait_after_ms: int = 100) -> None:
        self._ensure_connected()
        entry = f"PRESS:{button.value}:{duration_ms}ms:{wait_after_ms}ms"
        self.action_log.append(entry)
        logger.info("[MockController] %s", entry)

        if self._real_time_delays:
            time.sleep((duration_ms + wait_after_ms) / 1000.0)

    def hold(self, button: Button) -> None:
        self._ensure_connected()
        self.held_buttons.add(button)
        entry = f"HOLD:{button.value}"
        self.action_log.append(entry)
        logger.info("[MockController] %s", entry)

    def release(self, button: Button) -> None:
        self._ensure_connected()
        self.held_buttons.discard(button)
        entry = f"RELEASE:{button.value}"
        self.action_log.append(entry)
        logger.info("[MockController] %s", entry)

    def release_all(self) -> None:
        self._ensure_connected()
        self.held_buttons.clear()
        self.action_log.append("RELEASE_ALL")
        logger.info("[MockController] RELEASE_ALL")

    def disconnect(self) -> None:
        self.connected = False
        self.action_log.append("DISCONNECT")
        logger.info("[MockController] Disconnected")

    def _ensure_connected(self) -> None:
        if not self.connected:
            raise RuntimeError("MockController is not connected.")