from pathlib import Path
import cv2
import numpy as np
import pytest
from src.adapters.capture.opencv_capture import ImageFixtureCaptureAdapter
from src.adapters.controller.mock_controller import MockControllerAdapter
from src.core.engine import BotEngine
from src.core.routine import RoutineStatus
from src.games.firered.detectors import FireRedStarterDetector
from src.games.firered.profile import FireRedStarterProfile
from src.games.firered.starter_routine import FireRedStarterRoutine, StarterState

PROFILE_PATH = Path("profiles/firered/starters/charmander.yaml")
RAW_DIR = Path("tests/fixtures/raw")


def _load_fixture_pair() -> tuple[np.ndarray, np.ndarray] | None:
    profile = FireRedStarterProfile.from_yaml(PROFILE_PATH)
    max_diff = profile.thresholds.screen_match_max_bgr_diff
    lab_frame: np.ndarray | None = None
    summary_frame: np.ndarray | None = None

    for img_path in sorted(RAW_DIR.glob("*.png")):
        frame = cv2.imread(str(img_path))
        if frame is None:
            continue
        lab_diff = np.linalg.norm(
            profile.rois.lab_table.crop(frame).mean(axis=(0, 1))
            - np.array(profile.reference_lab_table_bgr)
        )
        sum_diff = np.linalg.norm(
            profile.rois.summary_header.crop(frame).mean(axis=(0, 1))
            - np.array(profile.reference_summary_header_bgr)
        )
        if lab_diff <= max_diff:
            lab_frame = frame
        elif sum_diff <= max_diff:
            summary_frame = frame

    if lab_frame is None or summary_frame is None:
        return None
    return lab_frame, summary_frame


def test_starter_routine_performs_soft_reset_on_normal_pokemon(tmp_path: Path) -> None:
    fixtures = _load_fixture_pair()
    if fixtures is None:
        pytest.skip("Lab and Summary fixtures required in tests/fixtures/raw.")

    lab_frame, summary_frame = fixtures
    lab_path = tmp_path / "01_lab.png"
    summary_path = tmp_path / "02_summary.png"
    cv2.imwrite(str(lab_path), lab_frame)
    cv2.imwrite(str(summary_path), summary_frame)

    profile = FireRedStarterProfile.from_yaml(PROFILE_PATH)
    detector = FireRedStarterDetector(profile)
    routine = FireRedStarterRoutine(detector=detector, evidence_dir=tmp_path, real_time_delays=False)
    capture = ImageFixtureCaptureAdapter([lab_path, lab_path, summary_path, summary_path], loop=False)
    controller = MockControllerAdapter(real_time_delays=False)

    engine = BotEngine(capture=capture, controller=controller, routine=routine, poll_interval_seconds=0.0)
    status = engine.run(max_steps=4)

    assert status == RoutineStatus.STOPPED
    assert engine.stats.attempts == 1
    assert routine.state == StarterState.SOFT_RESET


def test_starter_routine_stops_immediately_when_shiny_detected(tmp_path: Path) -> None:
    fixtures = _load_fixture_pair()
    if fixtures is None:
        pytest.skip("Lab and Summary fixtures required in tests/fixtures/raw.")

    _, summary_frame = fixtures
    profile = FireRedStarterProfile.from_yaml(PROFILE_PATH)
    shiny_frame = summary_frame.copy()
    h, w = shiny_frame.shape[:2]

    border = profile.rois.portrait_border
    shiny_frame[
        int(border.y * h) : int(border.y * h) + 25,
        int(border.x * w) : int((border.x + border.width) * w),
    ] = (245, 230, 150)

    star = profile.rois.shiny_star
    shiny_frame[
        int((star.y + star.height * 0.25) * h) : int((star.y + star.height * 0.75) * h),
        int((star.x + star.width * 0.25) * w) : int((star.x + star.width * 0.75) * w),
    ] = (30, 220, 250)

    shiny_path = tmp_path / "shiny_summary.png"
    cv2.imwrite(str(shiny_path), shiny_frame)

    detector = FireRedStarterDetector(profile)
    routine = FireRedStarterRoutine(detector=detector, evidence_dir=tmp_path, real_time_delays=False)
    routine.state = StarterState.CHECK_SHINY

    capture = ImageFixtureCaptureAdapter([shiny_path], loop=False)
    controller = MockControllerAdapter(real_time_delays=False)

    engine = BotEngine(capture=capture, controller=controller, routine=routine, poll_interval_seconds=0.0)
    status = engine.run()

    assert status == RoutineStatus.SHINY_FOUND
    assert engine.stats.attempts == 1
    assert list(tmp_path.glob("shiny_attempt_1_*.png"))
    
def test_starter_routine_stops_on_near_miss_for_manual_verification(tmp_path: Path) -> None:
    fixtures = _load_fixture_pair()
    if fixtures is None:
        pytest.skip("Lab and Summary fixtures required in tests/fixtures/raw.")

    _, summary_frame = fixtures
    profile = FireRedStarterProfile.from_yaml(PROFILE_PATH)
    borderline_frame = summary_frame.copy()
    h, w = borderline_frame.shape[:2]

    # Inject a subtle gold patch (~1.2% of star ROI, below 2.2% threshold but >= 0.8% near-miss)
    star = profile.rois.shiny_star
    sx1 = int((star.x + star.width * 0.35) * w)
    sy1 = int((star.y + star.height * 0.35) * h)
    sx2 = int((star.x + star.width * 0.65) * w)
    sy2 = int((star.y + star.height * 0.65) * h)
    borderline_frame[sy1:sy2, sx1:sx2] = (30, 220, 250)

    borderline_path = tmp_path / "borderline_summary.png"
    cv2.imwrite(str(borderline_path), borderline_frame)

    detector = FireRedStarterDetector(profile)
    routine = FireRedStarterRoutine(detector=detector, evidence_dir=tmp_path, real_time_delays=False)
    routine.state = StarterState.CHECK_SHINY

    capture = ImageFixtureCaptureAdapter([borderline_path], loop=False)
    controller = MockControllerAdapter(real_time_delays=False)

    engine = BotEngine(capture=capture, controller=controller, routine=routine, poll_interval_seconds=0.0)
    status = engine.run()

    assert status == RoutineStatus.SHINY_FOUND
    assert engine.stats.attempts == 1
    assert list(tmp_path.glob("shiny_attempt_1_*.png"))