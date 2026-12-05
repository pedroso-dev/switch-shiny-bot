from collections import deque
import time
import cv2
import numpy as np

from src.adapters.capture.opencv_capture import ImageFixtureCaptureAdapter
from src.core.models import Button, HuntStats, NormalizedROI
from src.core.ports import ControllerPort, VideoCapturePort
from src.core.routine import StepResult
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
        self._state_name = "STARTING"
        self._status_message = "Inicializando..."
        self._last_action = "Nenhuma"
        self._attempts = 0
        self._elapsed = "00:00:00"
        self._window_initialized = False
        self._frame_timestamps: deque[float] = deque(maxlen=60)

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
        if self._last_frame is not None:
            self.render(self._last_frame, new_frame=False)

    def set_last_action(self, action: str) -> None:
        self._last_action = action
        if self._last_frame is not None:
            self.render(self._last_frame, new_frame=False)

    def render(self, frame: np.ndarray, new_frame: bool = True) -> None:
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
        cv2.rectangle(overlay, (0, 0), (canvas.shape[1], 74), (15, 15, 15), -1)
        cv2.addWeighted(overlay, 0.80, canvas, 0.20, 0, canvas)

        header_text = (
            f"Estado: {self._state_name} | Tentativas: {self._attempts} | "
            f"Tempo: {self._elapsed} | {fps_label}"
        )
        cv2.putText(canvas, header_text, (14, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.56, (80, 235, 120), 2, cv2.LINE_AA)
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
        if key in (ord("q"), ord("Q"), 27):
            raise KeyboardInterrupt("Janela de monitoramento fechada pelo usuario.")

    def close(self) -> None:
        if self._window_initialized:
            cv2.destroyAllWindows()
            self._window_initialized = False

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