from pathlib import Path
import numpy as np

from src.adapters.controller.mock_controller import MockControllerAdapter
from src.adapters.persistence.json_hunt_repository import JsonHuntRepository
from src.core.engine import BotEngine
from src.core.models import HuntSession, HuntStats
from src.core.ports import ControllerPort, VideoCapturePort
from src.core.routine import HuntRoutine, RoutineStatus, StepResult


class _DummyCapture(VideoCapturePort):
    def open(self) -> None:
        pass

    def read_frame(self) -> np.ndarray:
        return np.zeros((10, 10, 3), dtype=np.uint8)

    def close(self) -> None:
        pass


class _CountingRoutine(HuntRoutine):
    def __init__(self, target_increments: int) -> None:
        self._remaining = target_increments

    def step(self, frame: np.ndarray, controller: ControllerPort, stats: HuntStats) -> StepResult:
        if self._remaining > 0:
            stats.attempts += 1
            self._remaining -= 1
            if self._remaining == 0:
                return StepResult(status=RoutineStatus.STOPPED, state_name="DONE")
            return StepResult(status=RoutineStatus.RUNNING, state_name="COUNTING")
        return StepResult(status=RoutineStatus.STOPPED, state_name="DONE")


def test_json_repository_saves_and_loads_session(tmp_path: Path) -> None:
    repo = JsonHuntRepository(base_dir=tmp_path)
    session = HuntSession(
        session_id="firered_starter_charmander",
        attempts=250,
        elapsed_seconds=7420.5,
        created_at="2026-12-02T12:00:00+00:00",
        updated_at="2026-12-02T14:03:40+00:00",
        status="IN_PROGRESS",
        metadata={"target": "charmander"},
    )

    repo.save(session)
    loaded = repo.load("firered_starter_charmander")

    assert loaded is not None
    assert loaded.attempts == 250
    assert loaded.elapsed_seconds == 7420.5
    assert loaded.metadata == {"target": "charmander"}


def test_bot_engine_resumes_attempts_across_sessions(tmp_path: Path) -> None:
    repo = JsonHuntRepository(base_dir=tmp_path)

    day1_engine = BotEngine(
        capture=_DummyCapture(),
        controller=MockControllerAdapter(),
        routine=_CountingRoutine(target_increments=3),
        poll_interval_seconds=0.0,
        repository=repo,
        session_id="charmander_hunt",
    )
    day1_engine.run()
    assert day1_engine.stats.attempts == 3

    day2_engine = BotEngine(
        capture=_DummyCapture(),
        controller=MockControllerAdapter(),
        routine=_CountingRoutine(target_increments=2),
        poll_interval_seconds=0.0,
        repository=repo,
        session_id="charmander_hunt",
    )
    day2_engine.run()
    assert day2_engine.stats.attempts == 5


def test_bot_engine_reset_stats_starts_from_zero(tmp_path: Path) -> None:
    repo = JsonHuntRepository(base_dir=tmp_path)

    first_engine = BotEngine(
        capture=_DummyCapture(),
        controller=MockControllerAdapter(),
        routine=_CountingRoutine(target_increments=4),
        poll_interval_seconds=0.0,
        repository=repo,
        session_id="charmander_hunt",
    )
    first_engine.run()

    reset_engine = BotEngine(
        capture=_DummyCapture(),
        controller=MockControllerAdapter(),
        routine=_CountingRoutine(target_increments=1),
        poll_interval_seconds=0.0,
        repository=repo,
        session_id="charmander_hunt",
        reset_stats=True,
    )
    reset_engine.run()
    assert reset_engine.stats.attempts == 1