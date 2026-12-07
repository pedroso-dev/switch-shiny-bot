import argparse
import logging
from pathlib import Path
import yaml

from src.adapters.capture.opencv_capture import ImageFixtureCaptureAdapter, OpenCVCaptureAdapter
from src.adapters.controller.mock_controller import MockControllerAdapter
from src.adapters.controller.pico_serial_controller import PicoSerialControllerAdapter
from src.adapters.persistence.json_hunt_repository import JsonHuntRepository
from src.adapters.ui.live_hud import LiveHudMonitor
from src.core.engine import BotEngine
from src.core.ports import ControllerPort, VideoCapturePort
from src.core.routine import RoutineStatus
from src.games.firered.detectors import FireRedStarterDetector
from src.games.firered.profile import FireRedStarterProfile
from src.games.firered.starter_routine import FireRedStarterRoutine


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%H:%M:%S",
    )


def build_capture(hardware_cfg: dict, fixture_dir: Path | None) -> VideoCapturePort:
    if fixture_dir is not None:
        images = sorted(fixture_dir.glob("*.png"))
        return ImageFixtureCaptureAdapter(images, loop=True)

    cap_cfg = hardware_cfg["capture"]
    return OpenCVCaptureAdapter(
        device_index=int(cap_cfg.get("device_index", 0)),
        width=int(cap_cfg["width"]),
        height=int(cap_cfg["height"]),
        fps=int(cap_cfg["fps"]),
        use_dshow=bool(cap_cfg.get("use_dshow", True)),
        device_name=cap_cfg.get("device_name"),
    )


def build_controller(hardware_cfg: dict, dry_run: bool) -> ControllerPort:
    driver = "mock" if dry_run else str(hardware_cfg["controller"]["driver"])
    if driver == "mock":
        return MockControllerAdapter(real_time_delays=True)
    if driver == "pico_serial":
        ctrl_cfg = hardware_cfg["controller"]
        return PicoSerialControllerAdapter(
            port=str(ctrl_cfg["serial_port"]),
            baud_rate=int(ctrl_cfg.get("baud_rate", 115200)),
        )
    raise NotImplementedError(f"Driver '{driver}' não suportado.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Switch Shiny Bot")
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
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Executa com MockControllerAdapter sem enviar comandos físicos.",
    )
    parser.add_argument(
        "--fixture-dir",
        type=Path,
        default=None,
        help="Diretório com PNGs para simular a captura offline.",
    )
    parser.add_argument(
        "--session-id",
        type=str,
        default=None,
        help="Identificador da sessão para salvar/retomar progresso (padrão: gerado pelo perfil).",
    )
    parser.add_argument(
        "--reset-stats",
        action="store_true",
        help="Zera o contador salvo da sessão antes de iniciar.",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Executa apenas no terminal sem abrir a janela de vídeo ao vivo.",
    )
    return parser.parse_args()


def main() -> None:
    configure_logging()
    args = parse_args()

    with args.hardware.open("r", encoding="utf-8") as file:
        hardware_cfg = yaml.safe_load(file)

    profile = FireRedStarterProfile.from_yaml(args.profile)
    detector = FireRedStarterDetector(profile)
    routine = FireRedStarterRoutine(detector=detector, real_time_delays=True)

    raw_capture = build_capture(hardware_cfg, args.fixture_dir)
    raw_controller = build_controller(hardware_cfg, dry_run=args.dry_run)

    hud: LiveHudMonitor | None = None
    if not args.headless:
        hud = LiveHudMonitor(profile=profile, detector=detector)
        capture: VideoCapturePort = hud.wrap_capture(raw_capture)
        controller: ControllerPort = hud.wrap_controller(raw_controller, raw_capture)
    else:
        capture = raw_capture
        controller = raw_controller

    session_id = args.session_id or f"{profile.game}_{profile.hunt_type}_{profile.target}"
    repository = JsonHuntRepository(base_dir=Path("data/sessions"))

    target_fps = max(1, int(hardware_cfg["capture"].get("fps", 60)))
    poll_interval = 0.0 if args.fixture_dir is None else (1.0 / target_fps)

    engine = BotEngine(
        capture=capture,
        controller=controller,
        routine=routine,
        poll_interval_seconds=poll_interval,
        repository=repository,
        session_id=session_id,
        reset_stats=args.reset_stats,
        on_step=hud.update_step if hud is not None else None,
    )
    final_status = engine.run()

    logging.info(
        "Execução finalizada (%s) | Total de tentativas: %d | Tempo acumulado: %s",
        final_status.value,
        engine.stats.attempts,
        engine.stats.format_elapsed(),
    )
    
    if hud is not None and final_status == RoutineStatus.SHINY_FOUND:
        hud.wait_for_acknowledgement()


if __name__ == "__main__":
    main()