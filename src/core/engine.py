from collections.abc import Callable
from datetime import datetime, timezone
import logging
import time

from src.core.models import HuntSession, HuntStats
from src.core.ports import ControllerPort, HuntRepositoryPort, VideoCapturePort
from src.core.routine import HuntRoutine, RoutineStatus, StepResult

logger = logging.getLogger(__name__)


class BotEngine:
    """Game-agnostic execution loop connecting capture, routine state machine, and controller."""

    def __init__(
        self,
        capture: VideoCapturePort,
        controller: ControllerPort,
        routine: HuntRoutine,
        poll_interval_seconds: float = 0.1,
        repository: HuntRepositoryPort | None = None,
        session_id: str | None = None,
        reset_stats: bool = False,
        on_step: Callable[[StepResult, HuntStats], None] | None = None,
    ) -> None:
        self._capture = capture
        self._controller = controller
        self._routine = routine
        self._poll_interval_seconds = poll_interval_seconds
        self.stats = HuntStats()
        self._repository = repository
        self._session_id = session_id
        self._reset_stats = reset_stats
        self._on_step = on_step

        if self._repository and self._session_id:
            self._initialize_session()

    def _initialize_session(self) -> None:
        assert self._repository is not None and self._session_id is not None

        if self._reset_stats:
            self._repository.delete(self._session_id)
            logger.info("Sessão '%s' reiniciada do zero (--reset-stats).", self._session_id)
            self._persist_session()
            return

        saved = self._repository.load(self._session_id)
        if saved is None:
            logger.info("Iniciando nova sessão persistida: '%s'.", self._session_id)
            self._persist_session()
            return

        self.stats.attempts = saved.attempts
        self.stats.previous_elapsed_seconds = saved.elapsed_seconds
        self.stats.created_at = datetime.fromisoformat(saved.created_at)
        self.stats.status = saved.status
        self.stats.metadata = dict(saved.metadata)
        self.stats.session_started_at = datetime.now(timezone.utc)
        
        if saved.status == "COMPLETED":
            logger.warning(
                "Atenção: a sessão '%s' já está marcada como COMPLETED (Shiny já registrado anteriormente). "
                "Use --reset-stats se quiser iniciar uma nova contagem do zero.",
                self._session_id,
            )

        logger.info(
            "Retomando sessão '%s': %d tentativas acumuladas | Tempo total: %s.",
            self._session_id,
            self.stats.attempts,
            self.stats.format_elapsed(),
        )

    def _persist_session(self) -> None:
        if not self._repository or not self._session_id:
            return

        now_iso = datetime.now(timezone.utc).isoformat()
        session = HuntSession(
            session_id=self._session_id,
            attempts=self.stats.attempts,
            elapsed_seconds=round(self.stats.total_elapsed_seconds, 2),
            created_at=self.stats.created_at.isoformat(),
            updated_at=now_iso,
            status=self.stats.status,
            metadata=dict(self.stats.metadata),
        )
        self._repository.save(session)

    def run(self, max_steps: int | None = None) -> RoutineStatus:
        steps = 0
        last_saved_attempts = self.stats.attempts
        last_saved_metadata = dict(self.stats.metadata)
        final_status = RoutineStatus.STOPPED
        logger.info("Iniciando loop do bot...")

        with self._capture, self._controller:
            try:
                while max_steps is None or steps < max_steps:
                    try:
                        frame = self._capture.read_frame()
                    except StopIteration:
                        logger.info("Sequência de frames encerrada.")
                        break

                    result = self._routine.step(frame, self._controller, self.stats)
                    steps += 1

                    if self._on_step is not None:
                        self._on_step(result, self.stats)

                    if (
                        self.stats.attempts != last_saved_attempts
                        or self.stats.metadata != last_saved_metadata
                    ):
                        self._persist_session()
                        last_saved_attempts = self.stats.attempts
                        last_saved_metadata = dict(self.stats.metadata)

                    if result.message:
                        logger.info(
                            "[Tentativa %d | Estado: %s] %s",
                            self.stats.attempts,
                            result.state_name,
                            result.message,
                        )

                    if result.status in (RoutineStatus.SHINY_FOUND, RoutineStatus.STOPPED):
                        final_status = result.status
                        if result.status == RoutineStatus.SHINY_FOUND:
                            self.stats.status = "COMPLETED"
                        return result.status

                    if self._poll_interval_seconds > 0:
                        time.sleep(self._poll_interval_seconds)
            except KeyboardInterrupt:
                logger.info("Execução interrompida pelo usuário (Ctrl+C).")
                final_status = RoutineStatus.STOPPED
                return RoutineStatus.STOPPED
            finally:
                self._controller.release_all()
                self._persist_session()

        return final_status