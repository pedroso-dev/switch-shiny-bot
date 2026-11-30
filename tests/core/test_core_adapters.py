from pathlib import Path
import numpy as np
import pytest
from src.adapters.capture.opencv_capture import ImageFixtureCaptureAdapter
from src.adapters.controller.mock_controller import MockControllerAdapter
from src.core.models import Button, NormalizedROI


def test_normalized_roi_crops_expected_dimensions() -> None:
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    roi = NormalizedROI(x=0.25, y=0.5, width=0.5, height=0.25)

    cropped = roi.crop(frame)

    assert cropped.shape == (180, 640, 3)


def test_normalized_roi_rejects_out_of_bounds_values() -> None:
    with pytest.raises(ValueError):
        NormalizedROI(x=0.8, y=0.1, width=0.3, height=0.2)


def test_mock_controller_tracks_actions_and_releases_on_exit() -> None:
    controller = MockControllerAdapter(real_time_delays=False)

    with controller:
        controller.hold(Button.A)
        assert Button.A in controller.held_buttons
        controller.press(Button.DOWN, duration_ms=50, wait_after_ms=60)

    assert controller.connected is False
    assert len(controller.held_buttons) == 0
    assert controller.action_log == [
        "CONNECT",
        "HOLD:A",
        "PRESS:DOWN:50ms:60ms",
        "RELEASE_ALL",
        "DISCONNECT",
    ]


def test_image_fixture_capture_reads_captured_frames() -> None:
    raw_fixtures = sorted(Path("tests/fixtures/raw").glob("*.png"))
    if not raw_fixtures:
        pytest.skip("No raw PNG fixtures present in tests/fixtures/raw.")

    with ImageFixtureCaptureAdapter(raw_fixtures, loop=False) as capture:
        first_frame = capture.read_frame()
        assert first_frame.shape[0] > 0
        assert first_frame.shape[1] > 0