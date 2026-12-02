import argparse
import logging
from pathlib import Path
import yaml
from src.adapters.capture.opencv_capture import ImageFixtureCaptureAdapter, OpenCVCaptureAdapter
from src.adapters.controller.mock_controller import MockControllerAdapter
from src.adapters.persistence.json_hunt_repository import JsonHuntRepository
from src.core.engine import BotEngine
from src.core.ports import ControllerPort, VideoCapturePort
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
        device_index=int(cap_cfg["device_index"]),
        width=int(cap_cfg["width"]),
        height=int(cap_cfg["height"]),
        fps=int(cap_cfg["fps"]),
        use_dshow=bool(cap_cfg.get("use_dshow", True)),
    )


def build_controller(hardware_cfg: dict, dry_run: bool) -> ControllerPort:
    driver = "mock" if dry_run else str(hardware_cfg["controller"]["driver"])
    if driver == "mock":
        return MockControllerAdapter(real_time_delays=True)
    raise NotImplementedError(
        f"Driver '{driver}' ainda não implementado. Use --dry-run enquanto a Raspberry Pi Pico não chega."
    )


def main() -> None:
    configure_logging()
    
    default_session_id = f"firered_starter_{profile_path.stem}"
    session_id = args.session_id or default_session_id
    repository = JsonHuntRepository(base_dir=Path("data/sessions"))
    
    engine = BotEngine(
        capture=capture,
        controller=controller,
        routine=routine,
        repository=repository,
        session_id=session_id,
        reset_stats=args.reset_stats,
    )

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
    args = parser.parse_args()

    with args.hardware.open("r", encoding="utf-8") as file:
        hardware_cfg = yaml.safe_load(file)

    profile = FireRedStarterProfile.from_yaml(args.profile)
    detector = FireRedStarterDetector(profile)
    routine = FireRedStarterRoutine(detector=detector, real_time_delays=True)

    capture = build_capture(hardware_cfg, args.fixture_dir)
    controller = build_controller(hardware_cfg, dry_run=args.dry_run)

    engine = BotEngine(capture=capture, controller=controller, routine=routine)
    final_status = engine.run()

    logging.info(
        "Execução finalizada (%s) | Total de tentativas: %d | Tempo: %.1fs",
        final_status.value,
        engine.stats.attempts,
        engine.stats.elapsed_seconds,
    )


if __name__ == "__main__":
    main()