from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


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
            raise ValueError("ROI exceeds normalized image bounds [0.0, 1.0].")

    def crop(self, frame: Any) -> Any:
        h, w = frame.shape[:2]
        x1 = int(round(self.x * w))
        y1 = int(round(self.y * h))
        x2 = int(round((self.x + self.width) * w))
        y2 = int(round((self.y + self.height) * h))
        return frame[y1:y2, x1:x2]


@dataclass
class HuntStats:
    attempts: int = 0
    previous_elapsed_seconds: float = 0.0
    session_started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    status: str = "IN_PROGRESS"
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def total_elapsed_seconds(self) -> float:
        current_run = max(0.0, (datetime.now(timezone.utc) - self.session_started_at).total_seconds())
        return self.previous_elapsed_seconds + current_run

    def format_elapsed(self) -> str:
        total = int(self.total_elapsed_seconds)
        hours, remainder = divmod(total, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


@dataclass
class HuntSession:
    session_id: str
    attempts: int
    elapsed_seconds: float
    created_at: str
    updated_at: str
    status: str = "IN_PROGRESS"
    metadata: dict[str, Any] = field(default_factory=dict)