from datetime import datetime
from enum import Enum
import logging
from pathlib import Path
import sys
import cv2
import numpy as np
import yaml
import argparse

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.adapters.capture.opencv_capture import OpenCVCaptureAdapter  # noqa: E402
from src.core.models import HuntStats, NormalizedROI  # noqa: E402
from src.games.firered.detectors import FireRedStarterDetector  # noqa: E402
from src.games.firered.profile import FireRedStarterProfile  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("live_shadow")


class ShadowPhase(str, Enum):
    WAITING_LAB = "AGUARDANDO_LAB"
    IN_LAB_READY = "NO_LABORATORIO"
    NAVIGATING_TO_SUMMARY = "INDO_PARA_SUMMARY"
    SUMMARY_CHECKED = "SUMMARY_AVALIADO"
    SHINY_ALERT = "SHINY_ENCONTRADO"


def draw_roi_box(
    canvas: np.ndarray,
    roi: NormalizedROI,
    label: str,
    color_bgr: tuple[int, int, int],
) -> None:
    h, w = canvas.shape[:2]
    x1 = int(round(roi.x * w))
    y1 = int(round(roi.y * h))
    x2 = int(round((roi.x + roi.width) * w))
    y2 = int(round((roi.y + roi.height) * h))
    cv2.rectangle(canvas, (x1, y1), (x2, y2), color_bgr, 2)
    cv2.putText(
        canvas,
        label,
        (x1, max(18, y1 - 6)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        color_bgr,
        1,
        cv2.LINE_AA,
    )


def play_shiny_beep() -> None:
    try:
        import winsound

        for freq in (880, 1175, 1568):
            winsound.Beep(freq, 250)
    except Exception:
        pass


def main() -> None:
    parser = argparse.ArgumentParser(description="Switch Shiny Bot - Modo Sombra")
    parser.add_argument(
        "--profile",
        type=Path,
        default=Path("profiles/firered/starters/charmander.yaml"),
        help="Caminho para o perfil YAML da caça.",
    )
    parser.add_argument(
        "--hardware",
        type=Path,
        default=Path("profiles/hardware.example.yaml"),
        help="Caminho para a configuração de hardware.",
    )
    args = parser.parse_args()

    with args.hardware.open("r", encoding="utf-8") as file:
        hardware_cfg = yaml.safe_load(file)

    profile = FireRedStarterProfile.from_yaml(args.profile)
    detector = FireRedStarterDetector(profile)
    stats = HuntStats()

    cap_cfg = hardware_cfg["capture"]
    capture = OpenCVCaptureAdapter(
        device_index=int(cap_cfg["device_index"]),
        width=int(cap_cfg["width"]),
        height=int(cap_cfg["height"]),
        fps=int(cap_cfg["fps"]),
        use_dshow=bool(cap_cfg.get("use_dshow", True)),
    )

    phase = ShadowPhase.WAITING_LAB
    last_eval_text = "Nenhuma avaliacao ainda"
    window_name = "Switch Shiny Bot - Modo Sombra (Co-Pilot) | [q] Sair"

    logger.info("Iniciando Modo Sombra ao vivo. Jogue normalmente no Switch!")
    logger.info("Pressione 'q' na janela de video para encerrar.")

    with capture:
        try:
            while True:
                raw_frame = capture.read_frame()
                in_lab = detector.is_lab_screen(raw_frame)
                in_summary = detector.is_summary_screen(raw_frame)

                if phase == ShadowPhase.WAITING_LAB:
                    if in_lab:
                        phase = ShadowPhase.IN_LAB_READY
                        logger.info(
                            "[Co-Pilot] Laboratorio detectado! Bot executaria: PICK_STARTER (A x3 + B x10)."
                        )

                elif phase == ShadowPhase.IN_LAB_READY:
                    if not in_lab:
                        phase = ShadowPhase.NAVIGATING_TO_SUMMARY
                        logger.info(
                            "[Co-Pilot] Saiu da mesa do lab. Aguardando voce abrir o Summary "
                            "(Bot faria: PLUS -> DOWN -> A -> A -> A)..."
                        )

                elif phase == ShadowPhase.NAVIGATING_TO_SUMMARY:
                    if in_summary:
                        stats.attempts += 1
                        evaluation = detector.evaluate_summary(raw_frame)
                        last_eval_text = (
                            f"Tentativa #{stats.attempts} | Shiny={evaluation.is_shiny} | "
                            f"Star={evaluation.gold_star_ratio:.4f} | Border={evaluation.cyan_border_ratio:.4f}"
                        )

                        if evaluation.is_shiny:
                            phase = ShadowPhase.SHINY_ALERT
                            out_dir = Path("debug_frames")
                            out_dir.mkdir(parents=True, exist_ok=True)
                            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                            saved = out_dir / f"shadow_shiny_{stats.attempts}_{ts}.png"
                            cv2.imwrite(str(saved), raw_frame)
                            play_shiny_beep()
                            logger.info("!!! SHINY DETECTADO !!! %s | Salvo em: %s", last_eval_text, saved)
                        else:
                            phase = ShadowPhase.SUMMARY_CHECKED
                            logger.info("[Co-Pilot] %s", last_eval_text)
                            logger.info(
                                "[Co-Pilot] Normal confirmado. Bot executaria: SOFT_RESET (A + B + PLUS + MINUS) agora!"
                            )
                    elif in_lab:
                        phase = ShadowPhase.IN_LAB_READY

                elif phase == ShadowPhase.SUMMARY_CHECKED:
                    if in_lab:
                        phase = ShadowPhase.IN_LAB_READY
                        logger.info(
                            "[Co-Pilot] De volta ao laboratorio apos reset! Pronto para a proxima tentativa."
                        )

                # Monta overlay visual sem alterar o frame original analisado pelo OpenCV
                display = raw_frame.copy()
                draw_roi_box(display, profile.rois.lab_table, "lab_table", (0, 255, 0) if in_lab else (120, 120, 120))
                draw_roi_box(
                    display,
                    profile.rois.summary_header,
                    "summary_header",
                    (0, 255, 255) if in_summary else (120, 120, 120),
                )
                draw_roi_box(display, profile.rois.portrait_border, "portrait_border", (255, 200, 0))
                draw_roi_box(display, profile.rois.shiny_star, "shiny_star", (0, 215, 255))

                hud_color = (0, 255, 0) if phase != ShadowPhase.SHINY_ALERT else (0, 215, 255)
                cv2.rectangle(display, (10, 10), (760, 75), (0, 0, 0), -1)
                cv2.putText(
                    display,
                    f"Fase: {phase.value} | Tentativas: {stats.attempts}",
                    (20, 35),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    hud_color,
                    2,
                    cv2.LINE_AA,
                )
                cv2.putText(
                    display,
                    last_eval_text,
                    (20, 62),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (255, 255, 255),
                    1,
                    cv2.LINE_AA,
                )

                cv2.imshow(window_name, display)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    break
        finally:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()