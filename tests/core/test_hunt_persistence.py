from pathlib import Path
import numpy as np

from src.adapters.controller.mock_controller import MockControllerAdapter
from src.adapters.persistence.json_hunt_repository import JsonHuntRepository
from src.core.engine import BotEngine
from src.core.models import HuntSession, HuntStats
from src.core.ports import ControllerPort, VideoCapturePort


class _DummyCapture(VideoCapturePort):
    def open(self) -> None:
        pass

    def read_frame(self) -> np.ndarray:
        return np.zeros((10, 10, 3), dtype=np.uint8)

    def close(self) -> None:
        pass


class _CountingRoutine:
    def __init__(self, target_increments: int) -> None:
        self._remaining = target_increments

    @property
    def is_completed(self) -> bool:
        return self._remaining <= 0

    def step(self, frame: np.ndarray, controller: ControllerPort, stats: HuntStats) -> None:
        if self._remaining > 0:
            stats.attempts += 1
            self._remaining -= 1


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

    # Dia 1: executa 3 tentativas e encerra
    day1_engine = BotEngine(
        capture=_DummyCapture(),
        controller=MockControllerAdapter(),
        routine=_CountingRoutine(target_increments=3),
        loop_delay=0.0,
        repository=repo,
        session_id="charmander_hunt",
    )
    day1_engine.run()
    assert day1_engine.stats.attempts == 3

    # Dia 2: retoma a mesma sessão e executa mais 2 tentativas
    day2_engine = BotEngine(
        capture=_DummyCapture(),
        controller=MockControllerAdapter(),
        routine=_CountingRoutine(target_increments=2),
        loop_delay=0.0,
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
        loop_delay=0.0,
        repository=repo,
        session_id="charmander_hunt",
    )
    first_engine.run()

    reset_engine = BotEngine(
        capture=_DummyCapture(),
        controller=MockControllerAdapter(),
        routine=_CountingRoutine(target_increments=1),
        loop_delay=0.0,
        repository=repo,
        session_id="charmander_hunt",
        reset_stats=True,
    )
    reset_engine.run()
    assert reset_engine.stats.attempts == 1