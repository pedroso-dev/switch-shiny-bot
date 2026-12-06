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
        self._summary_attempts = 0
        self._waiting_summary_until = 0.0
        self._lab_settle_until = 0.0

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
            self._summary_attempts = 0
            self._waiting_summary_until = 0.0
            self.state = StarterState.OPEN_SUMMARY
            return StepResult(
                status=RoutineStatus.RUNNING,
                state_name=self.state.value,
                message="Inicial escolhido e diálogo do rival concluído. Abrindo menu Pokémon...",
            )

        if self.state == StarterState.OPEN_SUMMARY:
            if self._detector.is_summary_screen(frame):
                self._summary_attempts = 0
                self._waiting_summary_until = 0.0
                self.state = StarterState.CHECK_SHINY
                return StepResult(
                    status=RoutineStatus.RUNNING,
                    state_name=self.state.value,
                    message="Tela de Summary detectada.",
                )

            if self._real_time_delays and time.monotonic() < self._waiting_summary_until:
                header_diff, white_ratio, bgr = self._detector.measure_summary_screen(frame)
                if header_diff < getattr(self, "_best_header_diff", 999.0):
                    self._best_header_diff = header_diff
                    self._best_white_ratio = white_ratio
                    self._best_header_bgr = bgr
                return StepResult(
                    status=RoutineStatus.RUNNING,
                    state_name=self.state.value,
                    message="",
                )

            self._summary_attempts += 1
            if self._summary_attempts > 3:
                best_diff = getattr(self, "_best_header_diff", 999.0)
                best_white = getattr(self, "_best_white_ratio", 0.0)
                best_bgr = getattr(self, "_best_header_bgr", (0, 0, 0))
                self._summary_attempts = 0
                self._waiting_summary_until = 0.0
                self._best_header_diff = 999.0
                self.state = StarterState.SOFT_RESET
                return StepResult(
                    status=RoutineStatus.RUNNING,
                    state_name=self.state.value,
                    message=(
                        f"Summary não abriu após 3 tentativas (diff={best_diff}, "
                        f"white={best_white}, bgr={best_bgr}). Reiniciando via soft-reset..."
                    ),
                )

            self._best_header_diff = 999.0
            self._open_summary_sequence(controller)
            self._waiting_summary_until = time.monotonic() + 2.0 if self._real_time_delays else 0.0
            return StepResult(
                status=RoutineStatus.RUNNING,
                state_name=self.state.value,
                message=f"Abrindo Summary do Pokémon (tentativa {self._summary_attempts}/3)...",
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
            near_miss = (
                evaluation.gold_star_ratio >= 0.008
                or evaluation.cyan_border_ratio >= 0.008
            )

            if evaluation.is_shiny or near_miss:
                saved_path = self._save_shiny_evidence(frame, stats.attempts)
                self._play_alert_sound()
                self.state = StarterState.COMPLETED
                label = (
                    "SHINY ENCONTRADO"
                    if evaluation.is_shiny
                    else "POSSÍVEL SHINY (CONFERIR MANUALMENTE)"
                )
                return StepResult(
                    status=RoutineStatus.SHINY_FOUND,
                    state_name=self.state.value,
                    message=(
                        f"{label} na tentativa {stats.attempts}! "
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
            self._lab_settle_until = 0.0
            self.state = StarterState.RETURN_TO_LAB
            return StepResult(
                status=RoutineStatus.RUNNING,
                state_name=self.state.value,
                message="Soft-reset executado (A + B + Start + Select).",
            )

        if self.state == StarterState.RETURN_TO_LAB:
            if self._detector.is_lab_screen(frame):
                if not self._real_time_delays:
                    self.state = StarterState.PICK_STARTER
                    return StepResult(
                        status=RoutineStatus.RUNNING,
                        state_name=self.state.value,
                        message="De volta à mesa do professor. Reiniciando ciclo.",
                    )

                now = time.monotonic()
                if self._lab_settle_until == 0.0:
                    self._lab_settle_until = now + 1.2
                    return StepResult(
                        status=RoutineStatus.RUNNING,
                        state_name=self.state.value,
                        message="Mesa do professor detectada. Aguardando fim do fade-in...",
                    )

                if now >= self._lab_settle_until:
                    self._lab_settle_until = 0.0
                    self.state = StarterState.PICK_STARTER
                    return StepResult(
                        status=RoutineStatus.RUNNING,
                        state_name=self.state.value,
                        message="Pronto na frente da Pokébola. Iniciando próximo ciclo.",
                    )

                return StepResult(
                    status=RoutineStatus.RUNNING,
                    state_name=self.state.value,
                    message="",
                )

            self._lab_settle_until = 0.0
            controller.press(Button.A, duration_ms=80, wait_after_ms=450)
            return StepResult(
                status=RoutineStatus.RUNNING,
                state_name=self.state.value,
                message="Avançando menus iniciais até carregar o save...",
            )

        return StepResult(status=RoutineStatus.SHINY_FOUND, state_name=self.state.value)

    def _select_starter_sequence(self, controller: ControllerPort) -> None:
        # 1. Press A until confirming the starter choice and clearing the fanfare
        controller.press(Button.A, duration_ms=80, wait_after_ms=900)
        controller.press(Button.A, duration_ms=80, wait_after_ms=900)
        controller.press(Button.A, duration_ms=80, wait_after_ms=1000)
        controller.press(Button.A, duration_ms=80, wait_after_ms=2800)

        # 2. Press B to decline the nickname and dismiss all dialogue of the rival picking their starter
        for _ in range(16):
            controller.press(Button.B, duration_ms=80, wait_after_ms=600)

    def _open_summary_sequence(self, controller: ControllerPort) -> None:
        # Open Start menu -> POKéMON (1st option) -> 1st party slot -> SUMMARY
        controller.press(Button.PLUS, duration_ms=80, wait_after_ms=600)
        controller.press(Button.A, duration_ms=80, wait_after_ms=1000)
        controller.press(Button.A, duration_ms=80, wait_after_ms=600)
        controller.press(Button.A, duration_ms=80, wait_after_ms=1200)

    def _perform_soft_reset(self, controller: ControllerPort) -> None:
        controller.hold(Button.A)
        controller.hold(Button.B)
        controller.hold(Button.PLUS)
        controller.hold(Button.MINUS)
        if self._real_time_delays:
            time.sleep(0.2)
        controller.release_all()
        if self._real_time_delays:
            time.sleep(2.0)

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