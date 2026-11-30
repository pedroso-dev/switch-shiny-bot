from datetime import datetime
from enum import Enum
from pathlib import Path
import time
import cv2
import numpy as np
from src.core.models import Button, HuntStats
from src.core.ports import ControllerPort
from src.core.routine import HuntRoutine, RoutineStatus, StepResult
from src.games.firered.detectors import FireRedStarterDetector


class StarterState(str, Enum):
    VERIFY_LAB = "VERIFY_LAB"
    PICK_STARTER = "PICK_STARTER"
    OPEN_SUMMARY = "OPEN_SUMMARY"
    CHECK_SHINY = "CHECK_SHINY"
    SOFT_RESET = "SOFT_RESET"
    RETURN_TO_LAB = "RETURN_TO_LAB"
    COMPLETED = "COMPLETED"


class FireRedStarterRoutine(HuntRoutine):
    """Finite state machine for soft-resetting FireRed starter Pokémon."""

    def __init__(
        self,
        detector: FireRedStarterDetector,
        evidence_dir: Path = Path("debug_frames"),
        real_time_delays: bool = True,
    ) -> None:
        self._detector = detector
        self._evidence_dir = evidence_dir
        self._real_time_delays = real_time_delays
        self.state = StarterState.VERIFY_LAB

    def step(self, frame: np.ndarray, controller: ControllerPort, stats: HuntStats) -> StepResult:
        if self.state == StarterState.VERIFY_LAB:
            if not self._detector.is_lab_screen(frame):
                return StepResult(
                    status=RoutineStatus.RUNNING,
                    state_name=self.state.value,
                    message="Aguardando tela do laboratório de Pallet...",
                )
            self.state = StarterState.PICK_STARTER
            return StepResult(
                status=RoutineStatus.RUNNING,
                state_name=self.state.value,
                message="Laboratório confirmado. Iniciando seleção do inicial.",
            )

        if self.state == StarterState.PICK_STARTER:
            self._select_starter_sequence(controller)
            self.state = StarterState.OPEN_SUMMARY
            return StepResult(
                status=RoutineStatus.RUNNING,
                state_name=self.state.value,
                message="Inicial recebido. Abrindo menu para chegar ao Summary.",
            )

        if self.state == StarterState.OPEN_SUMMARY:
            if self._detector.is_summary_screen(frame):
                self.state = StarterState.CHECK_SHINY
                return StepResult(
                    status=RoutineStatus.RUNNING,
                    state_name=self.state.value,
                    message="Tela de Summary detectada.",
                )
            self._open_summary_sequence(controller)
            return StepResult(
                status=RoutineStatus.RUNNING,
                state_name=self.state.value,
                message="Navegando até a tela de Summary...",
            )

        if self.state == StarterState.CHECK_SHINY:
            if not self._detector.is_summary_screen(frame):
                self.state = StarterState.OPEN_SUMMARY
                return StepResult(
                    status=RoutineStatus.RUNNING,
                    state_name=self.state.value,
                    message="Aguardando estabilização da tela de Summary...",
                )

            stats.attempts += 1
            evaluation = self._detector.evaluate_summary(frame)

            if evaluation.is_shiny:
                saved_path = self._save_shiny_evidence(frame, stats.attempts)
                self._play_alert_sound()
                self.state = StarterState.COMPLETED
                return StepResult(
                    status=RoutineStatus.SHINY_FOUND,
                    state_name=self.state.value,
                    message=(
                        f"SHINY ENCONTRADO na tentativa {stats.attempts}! "
                        f"(star={evaluation.gold_star_ratio}, border={evaluation.cyan_border_ratio}) "
                        f"Salvo em: {saved_path}"
                    ),
                )

            self.state = StarterState.SOFT_RESET
            return StepResult(
                status=RoutineStatus.RUNNING,
                state_name=self.state.value,
                message=(
                    f"Não é shiny (star={evaluation.gold_star_ratio}, "
                    f"border={evaluation.cyan_border_ratio}). Preparando soft-reset..."
                ),
            )

        if self.state == StarterState.SOFT_RESET:
            self._perform_soft_reset(controller)
            self.state = StarterState.RETURN_TO_LAB
            return StepResult(
                status=RoutineStatus.RUNNING,
                state_name=self.state.value,
                message="Soft-reset executado (A + B + Start + Select).",
            )

        if self.state == StarterState.RETURN_TO_LAB:
            if self._detector.is_lab_screen(frame):
                self.state = StarterState.PICK_STARTER
                return StepResult(
                    status=RoutineStatus.RUNNING,
                    state_name=self.state.value,
                    message="De volta ao laboratório. Iniciando próximo ciclo.",
                )
            controller.press(Button.A, duration_ms=80, wait_after_ms=350)
            return StepResult(
                status=RoutineStatus.RUNNING,
                state_name=self.state.value,
                message="Avançando tela inicial até carregar o save...",
            )

        return StepResult(status=RoutineStatus.SHINY_FOUND, state_name=self.state.value)

    def _select_starter_sequence(self, controller: ControllerPort) -> None:
        # Interage com a Pokébola, confirma escolha e recusa apelido
        controller.press(Button.A, duration_ms=80, wait_after_ms=900)
        controller.press(Button.A, duration_ms=80, wait_after_ms=900)
        controller.press(Button.A, duration_ms=80, wait_after_ms=1200)
        # Recusa apelido (B) e avança diálogo do Prof. Carvalho e do rival
        for _ in range(10):
            controller.press(Button.B, duration_ms=80, wait_after_ms=650)

    def _open_summary_sequence(self, controller: ControllerPort) -> None:
        controller.press(Button.PLUS, duration_ms=80, wait_after_ms=450)
        controller.press(Button.DOWN, duration_ms=80, wait_after_ms=250)
        controller.press(Button.A, duration_ms=80, wait_after_ms=700)
        controller.press(Button.A, duration_ms=80, wait_after_ms=350)
        controller.press(Button.A, duration_ms=80, wait_after_ms=900)

    def _perform_soft_reset(self, controller: ControllerPort) -> None:
        controller.hold(Button.A)
        controller.hold(Button.B)
        controller.hold(Button.PLUS)
        controller.hold(Button.MINUS)
        if self._real_time_delays:
            time.sleep(0.2)
        controller.release_all()
        if self._real_time_delays:
            time.sleep(1.5)

    def _save_shiny_evidence(self, frame: np.ndarray, attempt: int) -> Path:
        self._evidence_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = self._evidence_dir / f"shiny_attempt_{attempt}_{timestamp}.png"
        cv2.imwrite(str(output_path), frame)
        return output_path

    def _play_alert_sound(self) -> None:
        try:
            import winsound

            for freq in (880, 1175, 1568):
                winsound.Beep(freq, 250)
        except Exception:
            pass