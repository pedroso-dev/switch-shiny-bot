from abc import ABC, abstractmethod
from types import TracebackType
import numpy as np
from src.core.models import Button, HuntSession


class VideoCapturePort(ABC):
    """Port for acquiring BGR video frames from a live device or offline replay."""

    @abstractmethod
    def open(self) -> None:
        """Initialize the video stream."""

    @abstractmethod
    def read_frame(self) -> np.ndarray:
        """Read and return the next BGR frame."""

    @abstractmethod
    def close(self) -> None:
        """Release underlying video resources."""

    def __enter__(self) -> "VideoCapturePort":
        self.open()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.close()


class ControllerPort(ABC):
    """Port for sending Nintendo Switch controller inputs."""

    @abstractmethod
    def connect(self) -> None:
        """Establish connection to the controller hardware or simulator."""

    @abstractmethod
    def press(self, button: Button, duration_ms: int = 80, wait_after_ms: int = 100) -> None:
        """Press and release a button with configurable hold and post-action delays."""

    @abstractmethod
    def hold(self, button: Button) -> None:
        """Hold a button down until explicitly released."""

    @abstractmethod
    def release(self, button: Button) -> None:
        """Release a previously held button."""

    @abstractmethod
    def release_all(self) -> None:
        """Release all buttons immediately."""

    @abstractmethod
    def disconnect(self) -> None:
        """Cleanly close the controller connection."""

    def __enter__(self) -> "ControllerPort":
        self.connect()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.release_all()
        self.disconnect()
        
class HuntRepositoryPort(ABC):
    @abstractmethod
    def load(self, session_id: str) -> HuntSession | None:
        """Load a previously saved hunt session, or None if it does not exist."""

    @abstractmethod
    def save(self, session: HuntSession) -> None:
        """Persist the current hunt session state."""

    @abstractmethod
    def delete(self, session_id: str) -> None:
        """Remove a saved hunt session."""