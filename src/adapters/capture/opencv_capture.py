import logging
from pathlib import Path
import threading
import time
import cv2
import numpy as np
from src.core.ports import VideoCapturePort

logger = logging.getLogger(__name__)


class OpenCVCaptureAdapter(VideoCapturePort):
    """Live HDMI capture card adapter locked to the console's native frame rate."""

    def __init__(
        self,
        device_index: int = 0,
        width: int = 1280,
        height: int = 720,
        fps: int = 60,
        use_dshow: bool = True,
        fourcc: str = "MJPG",
        device_name: str | None = None,
    ) -> None:
        self._device_index = device_index
        self._device_name = device_name
        self._width = width
        self._height = height
        self._fps = fps
        self._use_dshow = use_dshow
        self._fourcc = fourcc
        self._cap: cv2.VideoCapture | None = None

        self._cond = threading.Condition()
        self._running = False
        self._thread: threading.Thread | None = None
        self._latest_frame: np.ndarray | None = None
        self._frame_id = 0
        self._last_returned_id = 0
        self._measured_fps = 0.0

    @property
    def measured_fps(self) -> float:
        return self._measured_fps

    def _resolve_device_index(self, backend: int) -> int:
        if not self._device_name:
            return self._device_index

        try:
            from cv2_enumerate_cameras import enumerate_cameras

            target = self._device_name.strip().lower()
            cameras = list(enumerate_cameras(backend))

            for cam in cameras:
                if cam.name.strip().lower() == target:
                    logger.info("Placa de captura '%s' localizada no índice %d.", cam.name, cam.index)
                    return int(cam.index)

            for cam in cameras:
                if target in cam.name.strip().lower():
                    logger.info("Placa de captura '%s' localizada (parcial) no índice %d.", cam.name, cam.index)
                    return int(cam.index)

            logger.warning(
                "Dispositivo '%s' não encontrado entre %s. Usando fallback device_index=%d.",
                self._device_name,
                [(c.index, c.name) for c in cameras],
                self._device_index,
            )
        except ImportError:
            logger.warning("cv2_enumerate_cameras não instalado; usando device_index=%d.", self._device_index)

        return self._device_index

    def open(self) -> None:
        backend = cv2.CAP_DSHOW if self._use_dshow else cv2.CAP_ANY
        resolved_index = self._resolve_device_index(backend)
        cap = cv2.VideoCapture(resolved_index, backend)
        if not cap.isOpened():
            raise RuntimeError(f"Não foi possível abrir o dispositivo de captura {resolved_index}.")

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._height)
        cap.set(cv2.CAP_PROP_FPS, self._fps)
        if self._fourcc:
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*self._fourcc))
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        fourcc_int = int(cap.get(cv2.CAP_PROP_FOURCC))
        actual_fourcc = "".join(chr((fourcc_int >> (8 * i)) & 0xFF) for i in range(4))
        actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        logger.info(
            "Captura iniciada: %dx%d | Codec: %s | Backend: %s",
            actual_w,
            actual_h,
            actual_fourcc,
            "DSHOW" if self._use_dshow else "MSMF",
        )

        self._cap = cap
        self._latest_frame = None
        self._frame_id = 0
        self._last_returned_id = 0
        self._measured_fps = 0.0
        self._running = True
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()

    def _capture_loop(self) -> None:
        window_start = time.perf_counter()
        window_frames = 0
        while self._running and self._cap is not None:
            ok, frame = self._cap.read()
            if not ok or frame is None:
                continue
            window_frames += 1
            now = time.perf_counter()
            elapsed = now - window_start
            if elapsed >= 0.5:
                self._measured_fps = window_frames / elapsed
                window_start = now
                window_frames = 0
            with self._cond:
                self._latest_frame = frame
                self._frame_id += 1
                self._cond.notify_all()

    def read_frame(self) -> np.ndarray:
        if self._cap is None or not self._running:
            raise RuntimeError("Dispositivo de captura não está aberto.")

        with self._cond:
            if self._frame_id <= self._last_returned_id:
                self._cond.wait(timeout=1.0)
            if self._latest_frame is None:
                raise RuntimeError("Falha ao ler frame da placa de captura (timeout).")
            self._last_returned_id = self._frame_id
            return self._latest_frame.copy()

    def close(self) -> None:
        self._running = False
        with self._cond:
            self._cond.notify_all()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None
        if self._cap is not None:
            self._cap.release()
            self._cap = None


class ImageFixtureCaptureAdapter(VideoCapturePort):
    """Offline frame reader for deterministic tests and dry-run replay."""

    def __init__(self, image_paths: list[Path], loop: bool = False) -> None:
        if not image_paths:
            raise ValueError("image_paths não pode estar vazio.")
        self._image_paths = image_paths
        self._loop = loop
        self._index = 0

    def open(self) -> None:
        self._index = 0

    def read_frame(self) -> np.ndarray:
        if self._index >= len(self._image_paths):
            if not self._loop:
                raise StopIteration("Todos os frames de fixture foram consumidos.")
            self._index = 0

        path = self._image_paths[self._index]
        self._index += 1
        frame = cv2.imread(str(path))
        if frame is None:
            raise FileNotFoundError(f"Não foi possível carregar a imagem: {path}")
        return frame

    def close(self) -> None:
        pass