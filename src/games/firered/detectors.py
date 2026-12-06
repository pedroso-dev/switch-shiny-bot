from dataclasses import dataclass
import cv2
import numpy as np
from src.core.models import NormalizedROI
from src.games.firered.profile import FireRedStarterProfile


@dataclass(frozen=True)
class ShinyEvaluation:
    is_shiny: bool
    gold_star_ratio: float
    cyan_border_ratio: float


class FireRedStarterDetector:
    """Computer vision checks for FireRed starter hunting."""

    def __init__(self, profile: FireRedStarterProfile) -> None:
        self._profile = profile

    def is_lab_screen(self, frame: np.ndarray) -> bool:
        return self._matches_reference_bgr(
            frame=frame,
            roi=self._profile.rois.lab_table,
            reference_bgr=self._profile.reference_lab_table_bgr,
        )

    def is_summary_screen(self, frame: np.ndarray) -> bool:
        if self.is_lab_screen(frame):
            return False
        header_diff, white_ratio, _ = self.measure_summary_screen(frame)
        if header_diff > self._profile.thresholds.screen_match_max_bgr_diff:
            return False
        return white_ratio >= 0.35

    def measure_summary_screen(self, frame: np.ndarray) -> tuple[float, float, tuple[int, int, int]]:
        crop = self._profile.rois.summary_header.crop(frame)
        mean_bgr = crop.mean(axis=(0, 1))
        header_diff = float(
            np.linalg.norm(mean_bgr - np.array(self._profile.reference_summary_header_bgr, dtype=np.float64))
        )

        portrait_crop = self._profile.rois.portrait_border.crop(frame)
        white_mask = cv2.inRange(portrait_crop, np.array([228, 228, 228]), np.array([255, 255, 255]))
        white_ratio = float(np.count_nonzero(white_mask)) / float(white_mask.size)
        bgr_tuple = (int(round(mean_bgr[0])), int(round(mean_bgr[1])), int(round(mean_bgr[2])))
        return round(header_diff, 2), round(white_ratio, 4), bgr_tuple

    def evaluate_summary(self, frame: np.ndarray) -> ShinyEvaluation:
        gold_star_ratio = self._compute_gold_star_ratio(frame)
        cyan_border_ratio = self._compute_cyan_border_ratio(frame)

        dual_match = (
            gold_star_ratio >= self._profile.thresholds.shiny_star_min_gold_ratio
            and cyan_border_ratio >= self._profile.thresholds.shiny_border_min_cyan_ratio
        )
        strong_star_match = gold_star_ratio >= 0.032

        return ShinyEvaluation(
            is_shiny=dual_match or strong_star_match,
            gold_star_ratio=round(gold_star_ratio, 4),
            cyan_border_ratio=round(cyan_border_ratio, 4),
        )

    def _matches_reference_bgr(
        self,
        frame: np.ndarray,
        roi: NormalizedROI,
        reference_bgr: tuple[int, int, int],
    ) -> bool:
        crop = roi.crop(frame)
        mean_bgr = crop.mean(axis=(0, 1))
        diff = float(np.linalg.norm(mean_bgr - np.array(reference_bgr, dtype=np.float64)))
        return diff <= self._profile.thresholds.screen_match_max_bgr_diff

    def _compute_gold_star_ratio(self, frame: np.ndarray) -> float:
        star_crop = self._profile.rois.shiny_star.crop(frame)
        hsv = cv2.cvtColor(star_crop, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, np.array([15, 90, 170]), np.array([38, 255, 255]))
        return float(np.count_nonzero(mask)) / float(mask.size)

    def _compute_cyan_border_ratio(self, frame: np.ndarray) -> float:
        border_crop = self._profile.rois.portrait_border.crop(frame)
        hsv = cv2.cvtColor(border_crop, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, np.array([80, 45, 160]), np.array([108, 255, 255]))
        return float(np.count_nonzero(mask)) / float(mask.size)