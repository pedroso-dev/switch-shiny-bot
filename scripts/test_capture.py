from pathlib import Path
import time
import cv2

OUTPUT_DIR = Path("tests/fixtures/raw")


def list_video_devices(max_index: int = 5) -> list[int]:
    available_devices: list[int] = []
    for index in range(max_index):
        capture = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if capture.isOpened():
            success, _ = capture.read()
            if success:
                available_devices.append(index)
            capture.release()
    return available_devices


def open_capture_device(device_index: int, width: int = 1280, height: int = 720, fps: int = 60) -> cv2.VideoCapture:
    capture = cv2.VideoCapture(device_index, cv2.CAP_DSHOW)
    capture.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    capture.set(cv2.CAP_PROP_FPS, fps)
    return capture


def main() -> None:
    print("Procurando dispositivos de vídeo disponíveis...")
    devices = list_video_devices()

    if not devices:
        print("Nenhum dispositivo encontrado. Verifique o cabo USB e se o OBS/Câmera estão fechados.")
        return

    print(f"Dispositivos encontrados nos índices: {devices}")
    raw_input = input(f"Digite o índice da placa de captura (padrão {devices[0]}): ").strip()
    device_index = int(raw_input) if raw_input else devices[0]

    capture = open_capture_device(device_index)
    if not capture.isOpened():
        print(f"Não foi possível abrir o dispositivo no índice {device_index}.")
        return

    actual_width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    actual_height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Captura iniciada em {actual_width}x{actual_height}.")
    print("Controles na janela: [s] salvar frame limpo | [q] sair")

    previous_time = time.perf_counter()
    saved_frames = 0

    try:
        while True:
            success, frame = capture.read()
            if not success:
                print("Falha ao ler o frame da placa de captura.")
                break

            current_time = time.perf_counter()
            current_fps = 1.0 / max(current_time - previous_time, 1e-6)
            previous_time = current_time

            preview = frame.copy()
            cv2.putText(
                preview,
                f"Idx:{device_index} | {actual_width}x{actual_height} | {current_fps:.1f} FPS | [s] Salvar [q] Sair",
                (16, 36),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 0),
                2,
            )

            cv2.imshow("Diagnostico de Captura - Switch", preview)
            key = cv2.waitKey(1) & 0xFF

            if key == ord("s"):
                saved_frames += 1
                timestamp = time.strftime("%Y%m%d_%H%M%S")
                file_path = OUTPUT_DIR / f"capture_{timestamp}_{saved_frames}.png"
                cv2.imwrite(str(file_path), frame)
                print(f"Frame salvo em: {file_path}")
            elif key == ord("q"):
                break
    finally:
        capture.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()