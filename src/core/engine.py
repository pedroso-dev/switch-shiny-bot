import logging
import time
from src.core.models import HuntStats
from src.core.ports import ControllerPort, VideoCapturePort
from src.core.routine import HuntRoutine, RoutineStatus

logger = logging.getLogger(__name__)


class BotEngine:
    """Game-agnostic execution loop connecting capture, routine state machine, and controller."""

    def __init__(
        self,
        capture: VideoCapturePort,
        controller: ControllerPort,
        routine: HuntRoutine,
        poll_interval_seconds: float = 0.1,
    ) -> None:
        self._capture = capture
        self._controller = controller
        self._routine = routine
        self._poll_interval_seconds = poll_interval_seconds
        self.stats = HuntStats()

    def run(self, max_steps: int | None = None) -> RoutineStatus:
        steps = 0
        logger.info("Iniciando loop do bot...")

        with self._capture, self._controller:
            try:
                while max_steps is None or steps < max_steps:
                    frame = self._capture.read_frame()
                    result = self._routine.step(frame, self._controller, self.stats)
                    steps += 1

                    if result.message:
                        logger.info(
                            "[Tentativa %d | Estado: %s] %s",
                            self.stats.attempts,
                            result.state_name,
                            result.message,
                        )

                    if result.status in (RoutineStatus.SHINY_FOUND, RoutineStatus.STOPPED):
                        self._controller.release_all()
                        return result.status

                    if self._poll_interval_seconds > 0:
                        time.sleep(self._poll_interval_seconds)

            except KeyboardInterrupt:
                logger.info("Execução interrompida pelo usuário (Ctrl+C).")
                self._controller.release_all()
                return RoutineStatus.STOPPED

        return RoutineStatus.STOPPED