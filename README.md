# switch-shiny-bot

An extensible, hardware-in-the-loop automated shiny hunting bot for **unmodified Nintendo Switch** consoles, powered by OpenCV computer vision, a finite state machine in Python, and USB HID controller emulation via Raspberry Pi Pico.

> **Status:** Active Development — Video capture diagnostics and reference frame pipeline implemented; microcontroller HID firmware and hunting routines in progress.

---

## Highlights

- **100% Stock Console Safe:** No custom firmware (CFW) or hardware console mods required. The PC reads the HDMI output via capture card and sends controller inputs through an emulated USB gamepad.
- **Multi-Game & Multi-Mode Architecture:** Built around a game-agnostic state machine and `Ports & Adapters` boundaries to support:
  - **Starters** (soft-reset + Summary screen verification)
  - **Static Encounters** (interaction + battle sparkle/timing detection)
  - **Wild Route Patrols** (automated grass movement, flee loops, auto-capture, and post-capture save)
- **Hardware-Decoupled & Testable:** Core decision logic and computer vision detectors run against recorded image fixtures (`dry-run` / `replay` modes) without requiring live console hardware.

---

## System Architecture

```mermaid
flowchart LR
    Switch[Nintendo Switch Dock] -->|HDMI Video| CapCard[USB Capture Card]
    CapCard -->|OpenCV Frames| Core[Python State Machine & Vision]
    Core -->|UART Serial Commands| TTL[CP2102 USB-TTL]
    TTL -->|TX / RX / GND| Pico[Raspberry Pi Pico RP2040]
    Pico -->|USB HID Gamepad| Switch
```

### Planned Repository Layout

```text
switch-shiny-bot/
├── profiles/                  # Declarative YAML configs (hardware, ROIs, delays, hunt policies)
│   ├── hardware.example.yaml
│   └── firered/
│       ├── starters/
│       ├── statics/
│       └── routes/
├── src/
│   ├── core/                  # Game-agnostic state machine, domain events, and port interfaces
│   ├── adapters/              # Pico serial driver, OpenCV capture, telemetry & alerts
│   └── games/
│       └── firered/           # FireRed-specific routines and shiny detectors
├── scripts/
│   └── test_capture.py        # Capture device discovery, FPS diagnostics, and fixture grabber
└── tests/
    └── fixtures/              # Reference frames for offline detector and state-machine tests
```

---

## Hardware Requirements & Wiring

### Bill of Materials (No Soldering Required)

| Component | Purpose |
| :--- | :--- |
| **Nintendo Switch + Dock** | Target console running the game |
| **HDMI to USB Capture Card** | Streams console video feed to the host PC |
| **Raspberry Pi Pico H (Pre-soldered headers)** | Emulates a wired Switch controller via USB HID |
| **CP2102 USB-to-TTL Serial Converter** | Bridges serial commands from PC to Pico UART |
| **3x Female-to-Female Jumper Wires** | Connects CP2102 serial pins to Pico GPIO |
| **Micro-USB Data Cable** | Connects Raspberry Pi Pico to the Switch Dock USB port |

### UART Wiring (PC ↔ Pico)

| CP2102 Pin | Raspberry Pi Pico Pin | Function |
| :--- | :--- | :--- |
| `TXD` | **Pin 2 (`GP1` / UART0 RX)** | Host PC sends button commands to Pico |
| `RXD` | **Pin 1 (`GP0` / UART0 TX)** | Pico acknowledges command execution |
| `GND` | **Pin 3 (`GND`)** | Common ground reference |

> **Warning:** Do **not** connect `5V` or `3V3` between the CP2102 and the Pico. The Pico is powered directly by the Nintendo Switch Dock over USB.

---

## Getting Started (Current Milestone)

Right now, you can validate your capture card connection and collect reference frames from your Switch:

1. **Clone the repository and create a virtual environment:**
   ```powershell
   git clone [https://github.com/pedroso-dev/switch-shiny-bot.git](https://github.com/pedroso-dev/switch-shiny-bot.git)
   cd switch-shiny-bot
   python -m venv .venv
   .\.venv\Scripts\activate
   ```

2. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Run the capture diagnostic tool** *(close OBS Studio or Windows Camera first)*:
   ```powershell
   python scripts/test_capture.py
   ```
   - Select the video device index corresponding to your Nintendo Switch.
   - Press **`s`** to save clean reference frames to `tests/fixtures/` or **`q`** to quit.

---

## Roadmap

- [x] Video capture diagnostic script & reference fixture capture (`scripts/test_capture.py`)
- [ ] Core finite state machine, domain events, and `ControllerPort` / `VideoCapturePort` interfaces
- [ ] Raspberry Pi Pico USB HID firmware + UART serial protocol
- [ ] ROI calibration utility (`scripts/calibrate_roi.py`)
- [ ] *Pokémon FireRed* Starter routine & Summary shiny detector
- [ ] *Pokémon FireRed* Static Encounter & Wild Route auto-capture routines
- [ ] Automated test suite (`pytest`) using offline image fixtures

---

## License

MIT