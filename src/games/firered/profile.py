from dataclasses import dataclass
from pathlib import Path
import yaml
from src.core.models import NormalizedROI


@dataclass(frozen=True)
class FireRedStarterROIs:
    lab_table: NormalizedROI
    summary_header: NormalizedROI
    portrait_border: NormalizedROI
    shiny_star: NormalizedROI


@dataclass(frozen=True)
class FireRedThresholds:
    shiny_star_min_gold_ratio: float
    shiny_border_min_cyan_ratio: float
    screen_match_max_bgr_diff: float


@dataclass(frozen=True)
class FireRedStarterProfile:
    game: str
    hunt_type: str
    target: str
    starter_slot: int
    rois: FireRedStarterROIs
    reference_lab_table_bgr: tuple[int, int, int]
    reference_summary_header_bgr: tuple[int, int, int]
    thresholds: FireRedThresholds

    @classmethod
    def from_yaml(cls, path: Path) -> "FireRedStarterProfile":
        with path.open("r", encoding="utf-8") as file:
            raw = yaml.safe_load(file)

        rois_data = raw["rois"]
        refs_data = raw["reference_colors_bgr"]
        thresh_data = raw["thresholds"]

        return cls(
            game=str(raw["game"]),
            hunt_type=str(raw["hunt_type"]),
            target=str(raw["target"]),
            starter_slot=int(raw["starter_slot"]),
            rois=FireRedStarterROIs(
                lab_table=NormalizedROI(**rois_data["lab_table"]),
                summary_header=NormalizedROI(**rois_data["summary_header"]),
                portrait_border=NormalizedROI(**rois_data["portrait_border"]),
                shiny_star=NormalizedROI(**rois_data["shiny_star"]),
            ),
            reference_lab_table_bgr=tuple(int(v) for v in refs_data["lab_table"]),  # type: ignore[arg-type]
            reference_summary_header_bgr=tuple(int(v) for v in refs_data["summary_header"]),  # type: ignore[arg-type]
            thresholds=FireRedThresholds(
                shiny_star_min_gold_ratio=float(thresh_data["shiny_star_min_gold_ratio"]),
                shiny_border_min_cyan_ratio=float(thresh_data["shiny_border_min_cyan_ratio"]),
                screen_match_max_bgr_diff=float(thresh_data["screen_match_max_bgr_diff"]),
            ),
        )