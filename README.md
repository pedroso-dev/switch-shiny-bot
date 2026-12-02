# switch-shiny-bot

🌐 **Language:** **English** | [Português (Brasil)](./README.pt-BR.md)

An extensible, hardware-in-the-loop automated shiny hunting bot for **unmodified Nintendo Switch** consoles, powered by OpenCV computer vision, a finite state machine in Python, persistent session tracking, and USB HID controller emulation via Raspberry Pi Pico.

> **Status:** Active Development — Core state machine engine, FireRed starter shiny detection, live Shadow Mode, and persistent session storage implemented; microcontroller USB HID firmware integration pending hardware arrival.

---

## Highlights

- **100% Stock Console Safe:** No custom firmware (CFW) or hardware console mods required. The PC reads the HDMI output via capture card and sends controller inputs through an emulated USB gamepad.
- **Multi-Game & Multi-Mode Architecture:** Built around a game-agnostic state machine and `Ports & Adapters` boundaries to support:
  - **Starters** (soft-reset + Summary screen verification)
  - **Static Encounters & Nature Filtering** (interaction + Summary *Trainer Memo* verification)
  - **EV Training & Wild Route Patrols** (automated battle loops, exact KO tracking, and auto-capture)
- **Cross-Session Persistence:** Automatically saves attempt counts, elapsed time, and routine metadata in atomic JSON session files (`data/sessions/`) so multi-day hunts resume seamlessly where you left off.
- **Hardware-Decoupled & Testable:** Core decision logic and computer vision detectors run against recorded image fixtures (`dry-run` / `replay` modes) and automated `pytest` suites without requiring live console hardware.

---

## System Architecture

```mermaid
flowchart LR
    Switch[Nintendo Switch Dock] -->|HDMI Video| CapCard[USB Capture Card]
    CapCard -->|OpenCV Frames| Core[Python State Machine & Vision]
    Core <-->|Atomic JSON| Storage[(Session Storage)]
    Core -->|UART Serial Commands| TTL[CP2102 USB-TTL]
    TTL -->|TX / RX / GND| Pico[Raspberry Pi Pico RP2040]
    Pico -->|USB HID Gamepad| Switch
```

### Repository Layout

```text
switch-shiny-bot/
├── data/
│   └── sessions/              # Local gitignored JSON files storing multi-day hunt progress
├── profiles/                  # Declarative YAML configs (hardware, ROIs, delays, hunt policies)
│   ├── hardware.example.yaml
│   └── firered/
│       └── starters/
│           └── charmander.yaml
├── src/
│   ├── main.py                # CLI entry point (--dry-run, --session-id, --reset-stats)
│   ├── core/                  # Game-agnostic state machine (BotEngine), models, and port interfaces
│   ├── adapters/              # OpenCV capture, Pico/Mock controllers, and JSON session repository
│   └── games/
│       └── firered/           # FireRed-specific routines, profiles, and shiny detectors
├── scripts/
│   ├── test_capture.py        # Capture device discovery, FPS diagnostics, and fixture grabber
│   ├── calibrate_roi.py       # Interactive normalized ROI selector and BGR/HSV color sampler
│   └── live_shadow.py         # Non-intrusive real-time ROI & detector overlay on live capture
└── tests/
    ├── core/                  # Engine, adapter, and session persistence unit tests
    ├── games/firered/         # Detector validation tests
    └── fixtures/              # Reference frames for offline detector and state-machine tests
```

---

## Hardware Requirements & Wiring

### Bill of Materials (No Soldering Required)

| Component | Purpose |
| :--- | :--- |
| **Nintendo Switch / Switch 2 + Dock** | Target console running the game (keep HDR disabled on Switch 2 for accurate color thresholds) |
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

## Getting Started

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

4. **Calibrate ROIs or preview live detection (Shadow Mode):**
   ```powershell
   python scripts/calibrate_roi.py
   python scripts/live_shadow.py
   ```

5. **Run the bot in Dry-Run mode & run the test suite:**
   ```powershell
   # Simulates button presses without requiring the Raspberry Pi Pico connected
   python -m src.main --dry-run

   # Start a fresh counter for the current session
   python -m src.main --dry-run --reset-stats

   # Run unit and fixture tests
   pytest
   ```

---

## Roadmap / Backlog

### Phase 1 — Core & Hardware
- [x] Ports & Adapters architecture, state machine engine (`BotEngine`), and unit test suite (`pytest`).
- [x] Interactive ROI calibrator (`calibrate_roi.py`) and live Shadow Mode (`live_shadow.py`).
- [x] Persistent hunt session storage and automatic cross-day resume (`JsonHuntRepository`, `--session-id`, `--reset-stats`).
- [ ] Physical integration with Raspberry Pi Pico (USB HID) + CP2102 USB-to-TTL serial adapter (`PicoSerialControllerAdapter`).

### Phase 2 — Pokémon FireRed / LeafGreen Routines
- [x] **Starter Shiny Hunt (Soft-Reset):** Dual-criteria shiny detection (gold star + cyan portrait border) and automated reset loop calibrated for Charmander.
- [ ] **Additional Starter Profiles:** ROI and reference color calibration for Bulbasaur and Squirtle.
- [ ] **Target Nature Hunting:** Reading the Pokémon's *Nature* from the *Trainer Memo* tab in the *Summary* screen (starters, gift Pokémon, and wild encounters), stopping when a target *Nature* is found.
- [ ] **Automated EV Training:** Fixed-route battle loop reading defeat/XP text boxes, calculating exact required KOs (accounting for *Macho Brace* and *Pokérus*), and stopping precisely at the target EV threshold (e.g., `252` EVs).

### Phase 3 — UI & Display Modes
- [ ] **Selection Launcher:** Startup screen to choose the game, routine, task parameters, hardware driver (`Dry-Run` vs `Pico COMx`), and display mode.
- [ ] **Compact Mode (Native HUD):** Minimizable window displaying only the Switch video feed with live status HUD and ROI overlays.
- [ ] **Stylized Dashboard Mode:** Full visual interface featuring target sprites, live telemetry counters, attempt/Nature logs, and Pause/Stop controls.

### Phase 4 — Streaming & Recording (OBS Studio)
- [ ] **Real-Time Metrics Exporter:** Atomic updates for individual `.txt` files (`GDI+ Text`) and `state.json` (attempts, timer, resets/hour, and cumulative odds).
- [ ] **Transparent Browser Source Overlay:** HTML/CSS overlay layout for OBS Studio with calibrated game framing and shiny alert animations.
- [ ] **Circular Video Replay Buffer:** In-memory rolling video buffer that automatically saves an `.mp4` clip upon shiny detection.

### Phase 5 — Multi-Game Expansion
- [ ] **Pokémon Sword & Shield:** Battle-entry *time-delta* shiny detection for static/wild encounters, Dynamax Adventures, and Masuda Method egg hatching.
- [ ] **Pokémon Scarlet & Violet:** Picnic egg collection & hatching (Masuda Method), Mass Outbreaks (*Let's Go* auto-battles), and Box Mass Release.

---

## License

MIT