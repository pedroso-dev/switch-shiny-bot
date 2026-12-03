from pathlib import Path
import cv2
import numpy as np
from src.core.ports import VideoCapturePort


class OpenCVCaptureAdapter(VideoCapturePort):
    """Live video capture adapter backed by OpenCV VideoCapture."""

    def __init__(
        self,
        device_index: int = 1,
        width: int = 1280,
        height: int = 720,
        fps: int = 60,
        use_dshow: bool = True,
    ) -> None:
        self._device_index = device_index
        self._width = width
        self._height = height
        self._fps = fps
        self._use_dshow = use_dshow
        self._capture: cv2.VideoCapture | None = None

    def open(self) -> None:
        api_preference = cv2.CAP_DSHOW if self._use_dshow else cv2.CAP_ANY
        capture = cv2.VideoCapture(self._device_index, api_preference)
        capture.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, self._width)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self._height)
        capture.set(cv2.CAP_PROP_FPS, self._fps)

        if not capture.isOpened():
            capture.release()
            raise RuntimeError(f"Unable to open video capture device at index {self._device_index}.")

        self._capture = capture

    def read_frame(self) -> np.ndarray:
        if self._capture is None:
            raise RuntimeError("Capture device is not open. Call open() first.")

        success, frame = self._capture.read()
        if not success or frame is None:
            raise RuntimeError("Failed to read frame from video capture device.")

        return frame

    def close(self) -> None:
        if self._capture is not None:
            self._capture.release()
            self._capture = None


class ImageFixtureCaptureAdapter(VideoCapturePort):
    """Offline capture adapter that replays static image files for testing and dry-runs."""

    def __init__(self, image_paths: list[Path], loop: bool = True) -> None:
        if not image_paths:
            raise ValueError("At least one fixture image path must be provided.")
        self._image_paths = image_paths
        self._loop = loop
        self._frames: list[np.ndarray] = []
        self._cursor = 0

    def open(self) -> None:
        loaded: list[np.ndarray] = []
        for path in self._image_paths:
            frame = cv2.imread(str(path))
            if frame is None:
                raise FileNotFoundError(f"Could not load fixture image: {path}")
            loaded.append(frame)
        self._frames = loaded
        self._cursor = 0

    def read_frame(self) -> np.ndarray:
        if not self._frames:
            raise RuntimeError("Fixture adapter is not open. Call open() first.")

        if self._cursor >= len(self._frames):
            if not self._loop:
                raise StopIteration("No more fixture frames available.")
            self._cursor = 0

        frame = self._frames[self._cursor].copy()
        self._cursor += 1
        return frame

    def close(self) -> None:
        self._frames.clear()
        self._cursor = 0