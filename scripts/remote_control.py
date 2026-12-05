import argparse
from pathlib import Path
import time

import cv2
import yaml

from src.adapters.controller.pico_serial_controller import PicoSerialControllerAdapter
from src.core.models import Button


# Códigos de teclas estendidas do OpenCV no Windows (waitKeyEx)
KEY_UP = 2490368
KEY_DOWN = 2621440
KEY_LEFT = 2424832
KEY_RIGHT = 2555904
KEY_F1 = 7340032
KEY_F2 = 7405568
KEY_F5 = 7602176


def build_key_map() -> dict[int, tuple[Button, str]]:
    return {
        KEY_UP: (Button.UP, "UP"),
        KEY_DOWN: (Button.DOWN, "DOWN"),
        KEY_LEFT: (Button.LEFT, "LEFT"),
        KEY_RIGHT: (Button.RIGHT, "RIGHT"),
        ord("w"): (Button.UP, "UP"),
        ord("W"): (Button.UP, "UP"),
        ord("s"): (Button.DOWN, "DOWN"),
        ord("S"): (Button.DOWN, "DOWN"),
        ord("a"): (Button.LEFT, "LEFT"),
        ord("A"): (Button.LEFT, "LEFT"),
        ord("d"): (Button.RIGHT, "RIGHT"),
        ord("D"): (Button.RIGHT, "RIGHT"),
        13: (Button.A, "A"),          # Enter
        ord("z"): (Button.A, "A"),
        ord("Z"): (Button.A, "A"),
        8: (Button.B, "B"),           # Backspace
        ord("x"): (Button.B, "B"),
        ord("X"): (Button.B, "B"),
        ord("c"): (Button.X, "X"),
        ord("C"): (Button.X, "X"),
        ord("v"): (Button.Y, "Y"),
        ord("V"): (Button.Y, "Y"),
        ord("q"): (Button.L, "L"),
        ord("Q"): (Button.L, "L"),
        ord("e"): (Button.R, "R"),
        ord("E"): (Button.R, "R"),
        ord("+"): (Button.PLUS, "PLUS"),
        ord("="): (Button.PLUS, "PLUS"),
        ord("-"): (Button.MINUS, "MINUS"),
        ord("_"): (Button.MINUS, "MINUS"),
        ord("h"): (Button.HOME, "HOME"),
        ord("H"): (Button.HOME, "HOME"),
    }


def try_connect(ctrl: PicoSerialControllerAdapter) -> tuple[bool, str]:
    try:
        ctrl.disconnect()
        ctrl.connect()
        return True, "CONECTADO"
    except Exception as exc:
        return False, f"ERRO: {exc}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Monitor ao vivo + controle remoto via teclado para Nintendo Switch.")
    parser.add_argument("--hardware", default="profiles/hardware.example.yaml", help="Caminho do YAML de hardware.")
    args = parser.parse_args()

    hw = yaml.safe_load(Path(args.hardware).read_text(encoding="utf-8"))
    cap_cfg = hw["capture"]
    ctrl_cfg = hw["controller"]

    backend = cv2.CAP_DSHOW if cap_cfg.get("use_dshow", True) else cv2.CAP_ANY
    cap = cv2.VideoCapture(int(cap_cfg["device_index"]), backend)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, int(cap_cfg.get("width", 1280)))
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, int(cap_cfg.get("height", 720)))
    cap.set(cv2.CAP_PROP_FPS, int(cap_cfg.get("fps", 60)))

    if not cap.isOpened():
        raise RuntimeError(f"Nao foi possivel abrir a placa de captura (indice {cap_cfg['device_index']}). Feche o OBS/Camera.")

    port = str(ctrl_cfg.get("serial_port", "COM5"))
    baud = int(ctrl_cfg.get("baud_rate", 115200))
    ctrl = PicoSerialControllerAdapter(port=port, baud_rate=baud)

    connected, status_msg = try_connect(ctrl)
    last_action = "Nenhum comando enviado"
    key_map = build_key_map()
    window_name = "Switch Live Monitor & Remote Control (ESC para sair)"

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                continue

            overlay = frame.copy()
            cv2.rectangle(overlay, (0, 0), (frame.shape[1], 68), (15, 15, 15), -1)
            cv2.addWeighted(overlay, 0.78, frame, 0.22, 0, frame)

            status_color = (80, 220, 100) if connected else (70, 70, 255)
            cv2.putText(
                frame,
                f"Pico ({port}): {status_msg} | Ultimo: {last_action}",
                (14, 26),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.62,
                status_color,
                2,
                cv2.LINE_AA,
            )
            cv2.putText(
                frame,
                "Setas/WASD: D-Pad | Enter/Z: A | Backspace/X: B | +/-: Plus/Minus | F1: L+R | F2: Reconectar | F5: Soft-Reset | ESC: Sair",
                (14, 54),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.48,
                (230, 230, 230),
                1,
                cv2.LINE_AA,
            )

            cv2.imshow(window_name, frame)
            key = cv2.waitKeyEx(1)
            if key == -1:
                continue
            if key == 27:  # ESC
                break

            if key == KEY_F2:
                connected, status_msg = try_connect(ctrl)
                last_action = "Reconectar serial"
                continue

            if not connected:
                last_action = "Pico desconectada (pressione F2 apos reconectar o cabo)"
                continue

            try:
                if key == KEY_F1:
                    ctrl.hold(Button.L)
                    ctrl.hold(Button.R)
                    time.sleep(0.15)
                    ctrl.release_all()
                    last_action = "L + R (Parear controle)"
                elif key == KEY_F5:
                    ctrl.hold(Button.A)
                    ctrl.hold(Button.B)
                    ctrl.hold(Button.PLUS)
                    ctrl.hold(Button.MINUS)
                    time.sleep(0.2)
                    ctrl.release_all()
                    last_action = "SOFT_RESET (A+B+PLUS+MINUS)"
                elif key in key_map:
                    button, label = key_map[key]
                    ctrl.press(button, duration_ms=90, wait_after_ms=0)
                    last_action = f"PRESS {label}"
            except Exception as exc:
                connected = False
                status_msg = f"FALHA: {exc}"
    finally:
        ctrl.disconnect()
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()