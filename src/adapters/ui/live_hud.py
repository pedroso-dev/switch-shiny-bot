from collections import deque
import time
import cv2
import numpy as np

from src.adapters.capture.opencv_capture import ImageFixtureCaptureAdapter
from src.core.models import Button, HuntStats, NormalizedROI
from src.core.ports import ControllerPort, VideoCapturePort
from src.core.routine import RoutineStatus, StepResult
from src.games.firered.detectors import FireRedStarterDetector
from src.games.firered.profile import FireRedStarterProfile


class LiveHudMonitor:
    """Real-time OpenCV HUD overlay showing live Switch video, ROIs, bot state, and inputs."""

    def __init__(
        self,
        profile: FireRedStarterProfile,
        detector: FireRedStarterDetector,
        window_name: str = "Switch Shiny Bot - Ao Vivo | [Q] ou [ESC] Encerrar",
    ) -> None:
        self._profile = profile
        self._detector = detector
        self._window_name = window_name
        self._capture_source: VideoCapturePort | None = None
        self._last_frame: np.ndarray | None = None
        self._shiny_frame: np.ndarray | None = None
        self._shiny_found = False
        self._state_name = "STARTING"
        self._status_message = "Inicializando..."
        self._last_action = "Nenhuma"
        self._attempts = 0
        self._elapsed = "00:00:00"
        self._window_initialized = False
        self._frame_timestamps: deque[float] = deque(maxlen=60)

    @property
    def is_shiny_found(self) -> bool:
        return self._shiny_found

    def wrap_capture(self, capture: VideoCapturePort) -> VideoCapturePort:
        self._capture_source = capture
        return _HudCaptureProxy(capture, self)

    def wrap_controller(self, controller: ControllerPort, capture: VideoCapturePort) -> ControllerPort:
        return _HudControllerProxy(controller, capture, self)

    def update_step(self, result: StepResult, stats: HuntStats) -> None:
        self._state_name = result.state_name
        if result.message:
            self._status_message = result.message
        self._attempts = stats.attempts
        self._elapsed = stats.format_elapsed()

        if result.status == RoutineStatus.SHINY_FOUND:
            self._shiny_found = True
            if self._last_frame is not None:
                self._shiny_frame = self._last_frame.copy()

        if self._last_frame is not None:
            self.render(self._last_frame, new_frame=False)

    def set_last_action(self, action: str) -> None:
        self._last_action = action
        if self._last_frame is not None:
            self.render(self._last_frame, new_frame=False)

    def render(self, frame: np.ndarray, new_frame: bool = True, allow_exit_key: bool = True) -> None:
        self._last_frame = frame
        if new_frame:
            self._frame_timestamps.append(time.perf_counter())

        hud_fps = 0.0
        if len(self._frame_timestamps) >= 2:
            span = self._frame_timestamps[-1] - self._frame_timestamps[0]
            if span > 0:
                hud_fps = (len(self._frame_timestamps) - 1) / span

        cap_fps = float(getattr(self._capture_source, "measured_fps", 0.0))
        fps_label = f"{hud_fps:.1f} FPS (Placa: {cap_fps:.1f})" if cap_fps > 0 else f"{hud_fps:.1f} FPS"

        canvas = frame.copy()

        in_lab = self._detector.is_lab_screen(frame)
        in_summary = self._detector.is_summary_screen(frame)

        self._draw_roi(canvas, self._profile.rois.lab_table, "lab_table", (0, 255, 0) if in_lab else (130, 130, 130))
        self._draw_roi(
            canvas,
            self._profile.rois.summary_header,
            "summary_header",
            (0, 255, 255) if in_summary else (130, 130, 130),
        )
        self._draw_roi(canvas, self._profile.rois.portrait_border, "portrait_border", (255, 200, 0))
        self._draw_roi(canvas, self._profile.rois.shiny_star, "shiny_star", (0, 215, 255))

        overlay = canvas.copy()
        bar_bg = (15, 45, 75) if self._shiny_found else (15, 15, 15)
        cv2.rectangle(overlay, (0, 0), (canvas.shape[1], 74), bar_bg, -1)
        cv2.addWeighted(overlay, 0.85, canvas, 0.15, 0, canvas)

        if self._shiny_found:
            header_text = (
                f"SHINY DETECTADO! Tentativa: {self._attempts} | Tempo: {self._elapsed} | "
                "Controle desconectado - [Q] ou [ESC] para fechar"
            )
            header_color = (0, 230, 255)
        else:
            header_text = (
                f"Estado: {self._state_name} | Tentativas: {self._attempts} | "
                f"Tempo: {self._elapsed} | {fps_label}"
            )
            header_color = (80, 235, 120)

        cv2.putText(canvas, header_text, (14, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.56, header_color, 2, cv2.LINE_AA)
        cv2.putText(
            canvas,
            f"Acao: {self._last_action} | Log: {self._status_message[:95]}",
            (14, 56),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            (240, 240, 240),
            1,
            cv2.LINE_AA,
        )

        if not self._window_initialized:
            cv2.namedWindow(self._window_name, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(self._window_name, 1120, 630)
            self._window_initialized = True

        cv2.imshow(self._window_name, canvas)
        key = cv2.waitKey(1) & 0xFF
        if allow_exit_key and key in (ord("q"), ord("Q"), 27):
            raise KeyboardInterrupt("Janela de monitoramento fechada pelo usuario.")

    def wait_for_acknowledgement(self, beep_interval_seconds: float = 4.0) -> None:
        frame = self._shiny_frame if self._shiny_frame is not None else self._last_frame
        if frame is None:
            return

        self._last_action = "AGUARDANDO CONFIRMACAO"
        last_beep = 0.0
        try:
            while True:
                now = time.monotonic()
                if now - last_beep >= beep_interval_seconds:
                    self._play_reminder_beep()
                    last_beep = now

                self.render(frame, new_frame=False, allow_exit_key=False)
                if cv2.getWindowProperty(self._window_name, cv2.WND_PROP_VISIBLE) < 1:
                    break

                key = cv2.waitKey(50) & 0xFF
                if key in (ord("q"), ord("Q"), 27):
                    break
        finally:
            self.close()

    def close(self) -> None:
        if self._window_initialized:
            cv2.destroyAllWindows()
            self._window_initialized = False

    def _play_reminder_beep(self) -> None:
        try:
            import winsound

            winsound.Beep(1175, 200)
            winsound.Beep(1568, 250)
        except Exception:
            pass

    def _draw_roi(
        self,
        canvas: np.ndarray,
        roi: NormalizedROI,
        label: str,
        color_bgr: tuple[int, int, int],
    ) -> None:
        h, w = canvas.shape[:2]
        x1 = int(round(roi.x * w))
        y1 = int(round(roi.y * h))
        x2 = int(round((roi.x + roi.width) * w))
        y2 = int(round((roi.y + roi.height) * h))
        cv2.rectangle(canvas, (x1, y1), (x2, y2), color_bgr, 2)
        cv2.putText(canvas, label, (x1, max(18, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.48, color_bgr, 1, cv2.LINE_AA)


class _HudCaptureProxy(VideoCapturePort):
    def __init__(self, inner: VideoCapturePort, hud: LiveHudMonitor) -> None:
        self._inner = inner
        self._hud = hud

    def open(self) -> None:
        self._inner.open()

    def read_frame(self) -> np.ndarray:
        frame = self._inner.read_frame()
        self._hud.render(frame, new_frame=True)
        return frame

    def close(self) -> None:
        if not self._hud.is_shiny_found:
            self._hud.close()
        self._inner.close()


class _HudControllerProxy(ControllerPort):
    def __init__(self, inner: ControllerPort, capture: VideoCapturePort, hud: LiveHudMonitor) -> None:
        self._inner = inner
        self._capture = capture
        self._hud = hud

    def connect(self) -> None:
        self._inner.connect()

    def press(self, button: Button, duration_ms: int = 80, wait_after_ms: int = 100) -> None:
        self._hud.set_last_action(f"PRESS {button.value}")
        self._inner.press(button, duration_ms=duration_ms, wait_after_ms=0)
        self._pump_live_video(wait_after_ms / 1000.0)

    def hold(self, button: Button) -> None:
        self._hud.set_last_action(f"HOLD {button.value}")
        self._inner.hold(button)

    def release(self, button: Button) -> None:
        self._hud.set_last_action(f"RELEASE {button.value}")
        self._inner.release(button)

    def release_all(self) -> None:
        self._hud.set_last_action("RELEASE_ALL")
        self._inner.release_all()

    def disconnect(self) -> None:
        self._inner.disconnect()

    def _pump_live_video(self, seconds: float) -> None:
        if seconds <= 0:
            return
        deadline = time.perf_counter() + seconds
        is_live_capture = not isinstance(self._capture, ImageFixtureCaptureAdapter)
        while time.perf_counter() < deadline:
            if is_live_capture:
                frame = self._capture.read_frame()
                self._hud.render(frame, new_frame=True)
            else:
                time.sleep(min(0.03, max(0.0, deadline - time.perf_counter())))