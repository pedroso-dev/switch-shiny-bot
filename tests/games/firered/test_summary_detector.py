from pathlib import Path
import cv2
import numpy as np
import pytest
from src.games.firered.detectors import FireRedStarterDetector
from src.games.firered.profile import FireRedStarterProfile

PROFILE_PATH = Path("profiles/firered/starters/charmander.yaml")
RAW_DIR = Path("tests/fixtures/raw")


@pytest.fixture()
def detector() -> FireRedStarterDetector:
    profile = FireRedStarterProfile.from_yaml(PROFILE_PATH)
    return FireRedStarterDetector(profile)


def _find_fixture_by_reference_bgr(target_bgr: tuple[int, int, int], roi_name: str) -> np.ndarray | None:
    profile = FireRedStarterProfile.from_yaml(PROFILE_PATH)
    roi = getattr(profile.rois, roi_name)

    for img_path in sorted(RAW_DIR.glob("*.png")):
        frame = cv2.imread(str(img_path))
        if frame is None:
            continue
        mean_bgr = roi.crop(frame).mean(axis=(0, 1))
        if float(np.linalg.norm(mean_bgr - np.array(target_bgr))) < 15.0:
            return frame
    return None


def test_detects_lab_screen_on_captured_fixture(detector: FireRedStarterDetector) -> None:
    profile = FireRedStarterProfile.from_yaml(PROFILE_PATH)
    lab_frame = _find_fixture_by_reference_bgr(profile.reference_lab_table_bgr, "lab_table")
    if lab_frame is None:
        pytest.skip("Lab fixture image not found in tests/fixtures/raw.")

    assert detector.is_lab_screen(lab_frame) is True
    assert detector.is_summary_screen(lab_frame) is False


def test_normal_charmander_summary_is_not_shiny(detector: FireRedStarterDetector) -> None:
    profile = FireRedStarterProfile.from_yaml(PROFILE_PATH)
    summary_frame = _find_fixture_by_reference_bgr(profile.reference_summary_header_bgr, "summary_header")
    if summary_frame is None:
        pytest.skip("Summary fixture image not found in tests/fixtures/raw.")

    assert detector.is_summary_screen(summary_frame) is True
    assert detector.is_lab_screen(summary_frame) is False

    result = detector.evaluate_summary(summary_frame)
    assert result.is_shiny is False
    assert result.gold_star_ratio < 0.01


def test_simulated_shiny_summary_is_detected(detector: FireRedStarterDetector) -> None:
    profile = FireRedStarterProfile.from_yaml(PROFILE_PATH)
    summary_frame = _find_fixture_by_reference_bgr(profile.reference_summary_header_bgr, "summary_header")
    if summary_frame is None:
        pytest.skip("Summary fixture image not found in tests/fixtures/raw.")

    shiny_frame = summary_frame.copy()
    h, w = shiny_frame.shape[:2]

    # Simulate cyan portrait border strip
    border = profile.rois.portrait_border
    bx1 = int(border.x * w)
    by1 = int(border.y * h)
    bx2 = int((border.x + border.width) * w)
    shiny_frame[by1 : by1 + 25, bx1:bx2] = (245, 230, 150)  # Cyan in BGR

    # Simulate gold shiny star inside the star ROI
    star = profile.rois.shiny_star
    sx1 = int((star.x + star.width * 0.25) * w)
    sy1 = int((star.y + star.height * 0.25) * h)
    sx2 = int((star.x + star.width * 0.75) * w)
    sy2 = int((star.y + star.height * 0.75) * h)
    shiny_frame[sy1:sy2, sx1:sx2] = (30, 220, 250)  # Gold in BGR

    result = detector.evaluate_summary(shiny_frame)
    assert result.is_shiny is True