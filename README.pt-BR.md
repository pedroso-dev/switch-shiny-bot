# switch-shiny-bot

🌐 **Idioma:** [English](./README.md) | **Português (Brasil)**

Bot automatizado de *shiny hunting* extensível (*hardware-in-the-loop*) para consoles **Nintendo Switch originais (sem desbloqueio)**, movido por visão computacional com OpenCV, máquina de estados finitos em Python, persistência de sessões e emulação de controle USB HID via Raspberry Pi Pico.

> **Status:** Em Desenvolvimento Ativo — Motor principal de máquina de estados, detecção de *shiny* para iniciais de *FireRed*, monitor HUD ao vivo (`LiveHudMonitor`), Modo Sombra ao vivo, armazenamento persistente de sessões e integração física USB HID + UART com Raspberry Pi Pico (`PicoSerialControllerAdapter`) implementados e validados.

---

## Destaques

- **100% Seguro para Consoles Originais:** Não requer desbloqueio (CFW) nem modificações físicas no console. O PC lê a saída HDMI pela placa de captura e envia comandos por meio de um controle USB emulado.
- **Arquitetura Multi-Jogo e Multi-Modo:** Construído em torno de uma máquina de estados agnóstica de jogo e fronteiras `Ports & Adapters` para suportar:
  - **Iniciais** (*soft-reset* + verificação da tela de *Summary*)
  - **Encontros Estáticos e Filtro de Nature** (interação + verificação da aba *Trainer Memo* no *Summary*)
  - **Treinamento de EVs e Patrulha em Rotas Selvagens** (ciclos automáticos de batalha, contagem exata de KOs e captura automática)
- **Persistência Entre Sessões:** Salva automaticamente o número de tentativas, o tempo decorrido e os metadados da rotina em arquivos JSON atômicos (`data/sessions/`), permitindo retomar caçadas de vários dias exatamente de onde pararam.
- **Desacoplado de Hardware e Testável:** A lógica central de decisão e os detectores de visão computacional rodam sobre imagens de referência gravadas (modos `dry-run` / `replay`) e suítes automatizadas com `pytest`, sem exigir o hardware ao vivo.

---

## Arquitetura do Sistema

```mermaid
flowchart LR
    Switch[Dock do Nintendo Switch] -->|Vídeo HDMI| CapCard[Placa de Captura USB]
    CapCard -->|Frames OpenCV| Core[Máquina de Estados & Visão Python]
    Core <-->|JSON Atômico| Storage[(Persistência de Sessões)]
    Core -->|Comandos Seriais UART| TTL[Conversor CP2102 USB-TTL]
    TTL -->|TX / RX / GND| Pico[Raspberry Pi Pico RP2040]
    Pico -->|Controle USB HID| Switch
```

### Estrutura do Repositório

```text
switch-shiny-bot/
├── data/
│   └── sessions/              # Arquivos JSON locais (ignorados no Git) com o progresso acumulado
├── firmware/
│   └── pico/                  # Firmware CircuitPython de controle USB HID (boot.py e code.py)
├── profiles/                  # Configurações declarativas YAML (hardware, ROIs, tempos, regras)
│   ├── hardware.example.yaml
│   └── firered/
│       └── starters/
│           └── charmander.yaml
├── src/
│   ├── main.py                # Ponto de entrada CLI (--dry-run, --headless, --session-id, --reset-stats)
│   ├── core/                  # Máquina de estados (BotEngine), modelos de domínio e portas
│   ├── adapters/              # Captura OpenCV, controles Pico/Mock, HUD ao vivo e repositório JSON
│   └── games/
│       └── firered/           # Rotinas, perfis e detectores específicos do FireRed
├── scripts/
│   ├── test_capture.py        # Diagnóstico da placa de captura, FPS e coleta de fixtures
│   ├── calibrate_roi.py       # Seletor interativo de ROIs normalizadas e amostragem BGR/HSV
│   ├── live_shadow.py         # Sobreposição não intrusiva das ROIs e detectores ao vivo
│   └── remote_control.py      # Controle remoto via teclado e monitor de vídeo ao vivo
└── tests/
    ├── core/                  # Testes unitários do motor, adaptadores e persistência de sessão
    ├── games/firered/         # Testes de validação dos detectores do FireRed
    └── fixtures/              # Frames de referência para testes offline sem console
```

---

## Requisitos de Hardware e Conexões

### Lista de Materiais (Sem Necessidade de Solda)

| Componente | Finalidade |
| :--- | :--- |
| **Nintendo Switch / Switch 2 + Dock** | Console alvo executando o jogo (mantenha o HDR desativado no Switch 2 para preservar as cores de referência) |
| **Placa de Captura HDMI para USB** | Transmite o vídeo do console para o PC |
| **Raspberry Pi Pico H (com pinos soldados)** | Emula um controle com fio do Switch via USB HID |
| **Conversor Serial CP2102 USB-para-TTL** | Faz a ponte serial entre os comandos do PC e a UART da Pico |
| **3x Jumpers Fêmea-Fêmea** | Conectam os pinos seriais do CP2102 aos pinos GPIO da Pico |
| **Cabo Micro-USB de Dados** | Conecta a Raspberry Pi Pico à porta USB do Dock do Switch |

### Conexão UART (PC ↔ Pico)

| Pino CP2102 | Pino Raspberry Pi Pico | Função |
| :--- | :--- | :--- |
| `TXD` | **Pino 2 (`GP1` / UART0 RX)** | PC envia comandos de botões para a Pico |
| `RXD` | **Pino 1 (`GP0` / UART0 TX)** | Pico confirma a execução dos comandos (`PONG` / `OK`) |
| `GND` | **Pino 3 (`GND`)** | Referência comum de terra |

> **Atenção:** **Não** conecte `5V` nem `3V3` entre o CP2102 e a Pico. A Raspberry Pi Pico é alimentada diretamente pela porta USB do Dock do Nintendo Switch.

### Configuração do Firmware na Raspberry Pi Pico (CircuitPython)

1. **Desconecte o CP2102 da porta USB do PC** antes de gravar o firmware na Pico (evita que a tensão residual de 3.3V no pino `GP1` interfira na detecção do botão `BOOTSEL`).
2. Baixe o firmware estável mais recente do **CircuitPython** (`.uf2`) para a Raspberry Pi Pico em [circuitpython.org/board/raspberry_pi_pico](https://circuitpython.org/board/raspberry_pi_pico/).
3. Com a Pico desconectada, pressione e segure o botão branco **`BOOTSEL`**, conecte o cabo **Micro-USB** ao PC e solte o botão após 2 segundos.
4. Arraste o arquivo `.uf2` para dentro da unidade **`RPI-RP2`**. A placa reiniciará automaticamente como **`CIRCUITPY`**.
5. Copie os arquivos `firmware/pico/boot.py` e `firmware/pico/code.py` para a raiz da unidade **`CIRCUITPY`**.
6. Desconecte o cabo Micro-USB da Pico para que o `boot.py` registre o descritor USB HID de controle com fio do Switch (`VID=0x0F0D`, `PID=0x0092`) na próxima energização.
7. Conecte o cabo Micro-USB da Pico em uma porta USB do **Dock do Nintendo Switch** e conecte o **CP2102** em uma porta USB do PC.

#### Validação Rápida da Comunicação Serial

Identifique a porta `COM` atribuída ao CP2102 (*Silicon Labs CP210x USB to UART Bridge*) e valide o *handshake* serial e o reconhecimento USB no Switch:

```powershell
python -c "import serial.tools.list_ports; print([(p.device, p.description) for p in serial.tools.list_ports.comports()])"
python -c "import serial, time; s = serial.Serial('COM5', 115200, timeout=1); time.sleep(0.2); s.write(b'\n'); time.sleep(0.05); s.reset_input_buffer(); s.write(b'PING\n'); print('Handshake:', s.readline()); s.write(b'STATUS\n'); print('USB Status:', s.readline()); s.close()"
```

Saída esperada: `Handshake: b'PONG\n'` e `USB Status: b'USB=1\n'` (quando conectada ao Dock do Switch).

---

## Primeiros Passos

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

3. **Execute o diagnóstico da placa de captura** *(feche o OBS Studio ou o app Câmera do Windows antes)*:
   ```powershell
   python scripts/test_capture.py
   ```
   - Selecione o índice do dispositivo de vídeo correspondente ao seu Nintendo Switch.
   - Pressione **`s`** para salvar frames limpos de referência em `tests/fixtures/` ou **`q`** para sair.

4. **Configure o perfil de hardware** em `profiles/hardware.example.yaml` *(a autodeteção localiza ambos os dispositivos automaticamente mesmo após reiniciar o PC)*:
   ```yaml
   capture:
     device_name: "USB Video" # localizado pelo nome amigável do dispositivo no Windows
     device_index: 0          # índice de fallback caso device_name não seja encontrado
     width: 1280
     height: 720
     fps: 60
     use_dshow: true

   controller:
     driver: "pico_serial"    # opções: "mock" | "pico_serial"
     serial_port: "auto"      # detecta o CP2102 via VID/PID 10C4:EA60 (ou informe "COM5")
     baud_rate: 115200
   ```

5. **Pareie o controle, calibre as ROIs ou visualize a detecção ao vivo:**
   ```powershell
   # Pareia a Pico como Jogador 1 (F1 = L+R) e posiciona o personagem pelo teclado
   python -m scripts.remote_control

   # Seleciona ROIs normalizadas e amostra cores BGR/HSV
   python scripts/calibrate_roi.py

   # Visualiza as ROIs ao vivo enquanto joga manualmente
   python scripts/live_shadow.py
   ```

6. **Execute o bot e a suíte de testes:**
   ```powershell
   # Executa os testes unitários e de fixtures
   pytest

   # Simula os comandos de controle sem enviar entradas ao Switch
   python -m src.main --dry-run

   # Executa a caçada ao vivo com janela HUD em tempo real (desconecta o controle e emite bipes ao achar Shiny; pressione Q ou ESC para fechar)
   python -m src.main

   # Executa apenas no terminal sem abrir a janela de vídeo ao vivo
   python -m src.main --headless

   # Inicia um contador zerado para a sessão atual
   python -m src.main --reset-stats
   ```

---

## Roadmap / Backlog

### Fase 1 — Núcleo & Hardware
- [x] Arquitetura Ports & Adapters, motor de estados (`BotEngine`) e suíte de testes unitários (`pytest`).
- [x] Calibrador interativo de ROIs (`calibrate_roi.py`), controle remoto via teclado (`remote_control.py`) e Modo Sombra ao vivo (`live_shadow.py`).
- [x] Armazenamento persistente de sessões e retomada automática entre dias diferentes (`JsonHuntRepository`, `--session-id`, `--reset-stats`).
- [x] Integração física com Raspberry Pi Pico (USB HID) + conversor serial CP2102 (`PicoSerialControllerAdapter`) com descoberta automática de porta serial por VID/PID e placa de captura por nome.

### Fase 2 — Rotinas Pokémon FireRed / LeafGreen
- [x] **Shiny Hunt de Iniciais (Soft-Reset):** Detecção dupla (estrela dourada + moldura ciano), trava *fail-safe* `near-miss`, alerta visual/sonoro persistente e reinício automático com perfil calibrado para Charmander.
- [ ] **Expansão de Perfis de Iniciais:** Calibração de ROIs e cores de referência para Bulbasaur e Squirtle.
- [ ] **Busca por Nature Específica:** Leitura da *Nature* na aba *Trainer Memo* do *Summary* (para iniciais, presentes e encontros selvagens), encerrando ao encontrar uma das *Natures* desejadas.
- [ ] **Treinamento de EVs Automatizado:** Ciclo de batalha em rotas fixas com leitura da caixa de derrota/XP, cálculo automático de KOs necessários (considerando *Macho Brace* e *Pokérus*) e parada exata ao atingir a meta (ex.: `252` EVs).

### Fase 3 — Interface & Modos de Exibição
- [ ] **Tela de Seleção (Launcher):** Interface inicial para escolher o jogo, a rotina, os parâmetros da tarefa, o hardware (`Dry-Run` vs `Pico COMx`) e o modo de visualização.
- [x] **Modo Compacto (HUD Nativo):** Janela redimensionável exibindo o vídeo do Switch com HUD de status em tempo real (estado, tentativas, tempo acumulado, botões pressionados) e ROIs sobrepostas (`LiveHudMonitor`).
- [ ] **Modo Dashboard Estilizado:** Interface visual completa com sprite do alvo, contadores em tempo real, histórico de tentativas/Natures e controles de Pausa/Parada.

### Fase 4 — Streaming & Gravação (OBS Studio)
- [ ] **Exportador de Métricas:** Atualização atômica em tempo real de arquivos `.txt` (`Texto GDI+`) e `state.json` (tentativas, cronômetro, ritmo de resets/hora e probabilidade acumulada).
- [ ] **Overlay Transparente:** Layout HTML/CSS para *Browser Source* no OBS Studio com moldura calibrada e alerta visual de *shiny*.
- [ ] **Replay Buffer de Vídeo:** Gravação circular em memória salvando automaticamente um clipe `.mp4` no momento em que um *shiny* for detectado.

### Fase 5 — Expansão para Outros Jogos
- [ ] **Pokémon Sword & Shield:** Detecção por *time-delta* em encontros estáticos/selvagens, Dynamax Adventures e ciclo de ovos (Método Masuda).
- [ ] **Pokémon Scarlet & Violet:** Automação de piquenique/ovos (Método Masuda), Mass Outbreaks (*Let's Go* auto-battles) e *Mass Release* de Boxes.

---

## Licença

MIT