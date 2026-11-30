from dataclasses import dataclass, field
from enum import Enum
import time
import numpy as np


class Button(str, Enum):
    A = "A"
    B = "B"
    X = "X"
    Y = "Y"
    L = "L"
    R = "R"
    ZL = "ZL"
    ZR = "ZR"
    PLUS = "PLUS"
    MINUS = "MINUS"
    HOME = "HOME"
    CAPTURE = "CAPTURE"
    UP = "UP"
    DOWN = "DOWN"
    LEFT = "LEFT"
    RIGHT = "RIGHT"


@dataclass(frozen=True)
class NormalizedROI:
    """Region of interest defined in normalized [0.0, 1.0] coordinates."""

    x: float
    y: float
    width: float
    height: float

    def __post_init__(self) -> None:
        if not (0.0 <= self.x < 1.0 and 0.0 <= self.y < 1.0):
            raise ValueError("ROI origin (x, y) must be within [0.0, 1.0).")
        if not (0.0 < self.width <= 1.0 and 0.0 < self.height <= 1.0):
            raise ValueError("ROI dimensions (width, height) must be within (0.0, 1.0].")
        if self.x + self.width > 1.0001 or self.y + self.height > 1.0001:
            raise ValueError("ROI bounds exceed normalized frame dimensions.")

    def crop(self, frame: np.ndarray) -> np.ndarray:
        frame_height, frame_width = frame.shape[:2]
        x1 = int(round(self.x * frame_width))
        y1 = int(round(self.y * frame_height))
        x2 = min(frame_width, int(round((self.x + self.width) * frame_width)))
        y2 = min(frame_height, int(round((self.y + self.height) * frame_height)))
        return frame[y1:y2, x1:x2]


@dataclass
class HuntStats:
    attempts: int = 0
    shinies_found: int = 0
    started_at: float = field(default_factory=time.monotonic)

    @property
    def elapsed_seconds(self) -> float:
        return time.monotonic() - self.started_at