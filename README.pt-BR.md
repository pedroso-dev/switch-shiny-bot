# switch-shiny-bot

[English](README.md) | **Português (Brasil)**

Um bot extensível de *shiny hunting* automatizado (*hardware-in-the-loop*) para consoles **Nintendo Switch originais (sem desbloqueio)**, utilizando visão computacional com OpenCV, máquina de estados finitos em Python e emulação de controle USB HID via Raspberry Pi Pico.

> **Status:** Em desenvolvimento ativo — Script de diagnóstico de captura de vídeo e pipeline de *frames* de referência implementados; firmware HID do microcontrolador e rotinas de caça em andamento.

---

## Destaques

- **100% Seguro para Consoles Originais:** Sem necessidade de *custom firmware* (CFW) ou modificações físicas no console. O PC lê a saída HDMI via placa de captura e envia comandos através de um controle USB emulado.
- **Arquitetura Multi-Jogo e Multi-Modo:** Construído em torno de uma máquina de estados agnóstica ao jogo e fronteiras `Ports & Adapters` para suportar:
  - **Iniciais (*Starters*):** *soft-reset* + verificação visual na tela de *Summary*.
  - **Encontros Estáticos:** interação + detecção de brilho (*sparkles*) e tempo de animação em batalha.
  - **Rotas Selvagens (Mato Alto):** patrulha automatizada no mato, fuga de encontros comuns, captura automática de *shinies* e salvamento pós-captura.
- **Desacoplado de Hardware e Testável:** A lógica principal de decisão e os detectores de visão computacional executam contra imagens gravadas (modos `dry-run` / `replay`) sem exigir o console conectado.

---

## Arquitetura do Sistema

```mermaid
flowchart LR
    Switch[Nintendo Switch Dock] -->|Vídeo HDMI| CapCard[Placa de Captura USB]
    CapCard -->|Frames OpenCV| Core[Máquina de Estados & Visão Python]
    Core -->|Comandos Seriais UART| TTL[Conversor USB-TTL CP2102]
    TTL -->|TX / RX / GND| Pico[Raspberry Pi Pico RP2040]
    Pico -->|Controle USB HID| Switch
```

### Estrutura Planejada do Repositório

```text
switch-shiny-bot/
├── profiles/                  # Configurações declarativas YAML (hardware, ROIs, delays, políticas)
│   ├── hardware.example.yaml
│   └── firered/
│       ├── starters/
│       ├── statics/
│       └── routes/
├── src/
│   ├── core/                  # Máquina de estados agnóstica, eventos de domínio e interfaces (Ports)
│   ├── adapters/              # Driver serial da Pico, captura OpenCV, telemetria e alertas
│   └── games/
│       └── firered/           # Rotinas e detectores específicos de Pokémon FireRed
├── scripts/
│   └── test_capture.py        # Descoberta de dispositivos de vídeo, diagnóstico de FPS e captura de fixtures
└── tests/
    └── fixtures/              # Frames de referência para testes offline dos detectores e estados
```

---

## Requisitos de Hardware e Ligação

### Lista de Materiais (Sem Necessidade de Solda)

| Componente | Função |
| :--- | :--- |
| **Nintendo Switch + Dock** | Console alvo onde o jogo é executado |
| **Placa de Captura HDMI para USB** | Transmite o sinal de vídeo do console para o PC |
| **Raspberry Pi Pico H (Pinos já soldados)** | Emula um controle com fio do Switch via USB HID |
| **Conversor Serial USB para TTL CP2102** | Faz a ponte serial entre o PC e a UART da Pico |
| **3x Cabos Jumper Fêmea-Fêmea** | Conecta os pinos seriais do CP2102 aos pinos GPIO da Pico |
| **Cabo Micro-USB de Dados** | Conecta a Raspberry Pi Pico à porta USB do Dock do Switch |

### Pinagem UART (PC ↔ Pico)

| Pino CP2102 | Pino Raspberry Pi Pico | Função |
| :--- | :--- | :--- |
| `TXD` | **Pino 2 (`GP1` / UART0 RX)** | PC envia comandos de botões para a Pico |
| `RXD` | **Pino 1 (`GP0` / UART0 TX)** | Pico confirma a execução dos comandos |
| `GND` | **Pino 3 (`GND`)** | Referência comum de terra |

> **Atenção:** **Não** conecte os pinos `5V` ou `3V3` entre o CP2102 e a Pico. A Raspberry Pi Pico já é alimentada diretamente pela porta USB do Dock do Nintendo Switch.

---

## Primeiros Passos (Marco Atual)

Nesta etapa, você já pode validar a conexão da sua placa de captura e coletar *frames* de referência do Switch:

1. **Clone o repositório e crie o ambiente virtual:**
   ```powershell
   git clone [https://github.com/pedroso-dev/switch-shiny-bot.git](https://github.com/pedroso-dev/switch-shiny-bot.git)
   cd switch-shiny-bot
   python -m venv .venv
   .\.venv\Scripts\activate
   ```

2. **Instale as dependências:**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Execute o script de diagnóstico de captura** *(feche o OBS Studio ou o app Câmera do Windows antes)*:
   ```powershell
   python scripts/test_capture.py
   ```
   - Selecione o índice do dispositivo de vídeo correspondente ao Nintendo Switch.
   - Pressione **`s`** para salvar *frames* limpos em `tests/fixtures/` ou **`q`** para sair.

---

## Roadmap

- [x] Script de diagnóstico de captura de vídeo e coleta de *fixtures* (`scripts/test_capture.py`)
- [ ] Máquina de estados finitos principal, eventos de domínio e interfaces `ControllerPort` / `VideoCapturePort`
- [ ] Firmware USB HID da Raspberry Pi Pico + protocolo serial UART
- [ ] Utilitário de calibração de ROIs (`scripts/calibrate_roi.py`)
- [ ] Rotina de Iniciais (*Starters*) e detector de *shiny* no *Summary* para *Pokémon FireRed*
- [ ] Rotinas de Encontros Estáticos e captura automática em Rotas Selvagens para *Pokémon FireRed*
- [ ] Suíte de testes automatizados (`pytest`) usando *fixtures* offline

---

## Licença

MIT