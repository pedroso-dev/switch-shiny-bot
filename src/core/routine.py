from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
import numpy as np
from src.core.models import HuntStats
from src.core.ports import ControllerPort


class RoutineStatus(str, Enum):
    RUNNING = "RUNNING"
    SHINY_FOUND = "SHINY_FOUND"
    STOPPED = "STOPPED"


@dataclass(frozen=True)
class StepResult:
    status: RoutineStatus
    state_name: str
    message: str = ""


class HuntRoutine(ABC):
    """Game-specific finite state machine contract."""

    @abstractmethod
    def step(self, frame: np.ndarray, controller: ControllerPort, stats: HuntStats) -> StepResult:
        """Process a single captured frame and execute the corresponding state action."""