from pathlib import Path
import sys
import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.core.models import NormalizedROI  # noqa: E402

RAW_FIXTURES_DIR = Path("tests/fixtures/raw")


def pick_image_path() -> Path:
    if len(sys.argv) > 1:
        custom_path = Path(sys.argv[1])
        if not custom_path.exists():
            raise FileNotFoundError(f"Imagem não encontrada: {custom_path}")
        return custom_path

    images = sorted(RAW_FIXTURES_DIR.glob("*.png"))
    if not images:
        raise FileNotFoundError(f"Nenhuma imagem PNG encontrada em {RAW_FIXTURES_DIR}.")

    print("Imagens disponíveis:")
    for idx, img_path in enumerate(images):
        print(f"  [{idx}] {img_path.name}")

    raw_choice = input("Escolha o número da imagem (padrão 0): ").strip()
    chosen_idx = int(raw_choice) if raw_choice else 0
    return images[chosen_idx]


def compute_color_stats(crop_bgr: np.ndarray) -> tuple[list[int], list[int]]:
    mean_bgr = [int(round(v)) for v in crop_bgr.mean(axis=(0, 1))]
    crop_hsv = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2HSV)
    mean_hsv = [int(round(v)) for v in crop_hsv.mean(axis=(0, 1))]
    return mean_bgr, mean_hsv


def main() -> None:
    image_path = pick_image_path()
    base_frame = cv2.imread(str(image_path))
    if base_frame is None:
        raise RuntimeError(f"Falha ao carregar a imagem: {image_path}")

    frame_height, frame_width = base_frame.shape[:2]
    preview_frame = base_frame.copy()
    recorded_rois: list[dict[str, object]] = []

    print(f"\nImagem carregada: {image_path.name} ({frame_width}x{frame_height})")
    print("Instruções na janela:")
    print("  1. Arraste o mouse para marcar a região desejada.")
    print("  2. Pressione ENTER ou ESPACO para confirmar a seleção.")
    print("  3. Pressione ESC ou 'c' quando terminar todas as seleções.\n")

    window_name = "Calibrador de ROI - [ENTER] Confirmar | [ESC] Finalizar"

    try:
        while True:
            cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(window_name, 960, 540)

            x_px, y_px, w_px, h_px = cv2.selectROI(
                window_name,
                preview_frame,
                fromCenter=False,
                showCrosshair=True,
            )

            cv2.destroyWindow(window_name)
            cv2.waitKey(1)

            if w_px <= 0 or h_px <= 0:
                break

            x1 = max(0, min(int(x_px), frame_width - 1))
            y1 = max(0, min(int(y_px), frame_height - 1))
            x2 = max(x1 + 1, min(int(x_px + w_px), frame_width))
            y2 = max(y1 + 1, min(int(y_px + h_px), frame_height))

            roi = NormalizedROI(
                x=round(x1 / frame_width, 6),
                y=round(y1 / frame_height, 6),
                width=round((x2 - x1) / frame_width, 6),
                height=round((y2 - y1) / frame_height, 6),
            )

            crop = roi.crop(base_frame)
            mean_bgr, mean_hsv = compute_color_stats(crop)

            roi_name = (
                input("Nome desta ROI (ex: summary_header, portrait_border, shiny_star): ").strip()
                or f"roi_{len(recorded_rois) + 1}"
            )

            recorded_rois.append(
                {
                    "name": roi_name,
                    "roi": roi,
                    "mean_bgr": mean_bgr,
                    "mean_hsv": mean_hsv,
                }
            )

            cv2.rectangle(preview_frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(
                preview_frame,
                roi_name,
                (x1, max(20, y1 - 8)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 255, 0),
                2,
            )
            print(f"  -> '{roi_name}' salva! BGR médio: {mean_bgr} | HSV médio: {mean_hsv}\n")
    finally:
        cv2.destroyAllWindows()

    if not recorded_rois:
        print("Nenhuma ROI selecionada.")
        return

    print("\n================ YAML GERADO ================")
    print("rois:")
    for item in recorded_rois:
        roi_obj: NormalizedROI = item["roi"]  # type: ignore[assignment]
        print(f"  {item['name']}:")
        print(f"    x: {roi_obj.x}")
        print(f"    y: {roi_obj.y}")
        print(f"    width: {roi_obj.width}")
        print(f"    height: {roi_obj.height}")
        print(f"    # reference_bgr: {item['mean_bgr']} | reference_hsv: {item['mean_hsv']}")
    print("=============================================")


if __name__ == "__main__":
    main()