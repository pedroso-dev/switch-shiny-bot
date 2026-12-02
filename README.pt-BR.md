# switch-shiny-bot

🌐 **Idioma:** [English](./README.md) | **Português (Brasil)**

Bot automatizado de *shiny hunting* extensível (*hardware-in-the-loop*) para consoles **Nintendo Switch originais (sem desbloqueio)**, movido por visão computacional com OpenCV, máquina de estados finitos em Python, persistência de sessões e emulação de controle USB HID via Raspberry Pi Pico.

> **Status:** Em Desenvolvimento Ativo — Motor principal de máquina de estados, detecção de *shiny* para iniciais de *FireRed*, Modo Sombra ao vivo e armazenamento persistente de sessões implementados; integração do firmware USB HID do microcontrolador aguardando a chegada do hardware.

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
├── profiles/                  # Configurações declarativas YAML (hardware, ROIs, tempos, regras)
│   ├── hardware.example.yaml
│   └── firered/
│       └── starters/
│           └── charmander.yaml
├── src/
│   ├── main.py                # Ponto de entrada CLI (--dry-run, --session-id, --reset-stats)
│   ├── core/                  # Máquina de estados (BotEngine), modelos de domínio e portas
│   ├── adapters/              # Captura OpenCV, controles Pico/Mock e repositório JSON
│   └── games/
│       └── firered/           # Rotinas, perfis e detectores específicos do FireRed
├── scripts/
│   ├── test_capture.py        # Diagnóstico da placa de captura, FPS e coleta de fixtures
│   ├── calibrate_roi.py       # Seletor interativo de ROIs normalizadas e amostragem BGR/HSV
│   └── live_shadow.py         # Sobreposição não intrusiva das ROIs e detectores ao vivo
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
| `RXD` | **Pino 1 (`GP0` / UART0 TX)** | Pico confirma a execução dos comandos |
| `GND` | **Pino 3 (`GND`)** | Referência comum de terra |

> **Atenção:** **Não** conecte `5V` nem `3V3` entre o CP2102 e a Pico. A Raspberry Pi Pico é alimentada diretamente pela porta USB do Dock do Nintendo Switch.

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

4. **Calibre as ROIs ou visualize a detecção ao vivo (Modo Sombra):**
   ```powershell
   python scripts/calibrate_roi.py
   python scripts/live_shadow.py
   ```

5. **Execute o bot em modo Dry-Run e rode a suíte de testes:**
   ```powershell
   # Simula os comandos de controle sem exigir a Raspberry Pi Pico conectada
   python -m src.main --dry-run

   # Inicia um contador zerado para a sessão atual
   python -m src.main --dry-run --reset-stats

   # Executa os testes unitários e de fixtures
   pytest
   ```

---

## Roadmap / Backlog

### Fase 1 — Núcleo & Hardware
- [x] Arquitetura Ports & Adapters, motor de estados (`BotEngine`) e suíte de testes unitários (`pytest`).
- [x] Calibrador interativo de ROIs (`calibrate_roi.py`) e Modo Sombra ao vivo (`live_shadow.py`).
- [x] Armazenamento persistente de sessões e retomada automática entre dias diferentes (`JsonHuntRepository`, `--session-id`, `--reset-stats`).
- [ ] Integração física com Raspberry Pi Pico (USB HID) + conversor serial CP2102 (`PicoSerialControllerAdapter`).

### Fase 2 — Rotinas Pokémon FireRed / LeafGreen
- [x] **Shiny Hunt de Iniciais (Soft-Reset):** Detecção dupla (estrela dourada + moldura ciano) e reinício automático com perfil calibrado para Charmander.
- [ ] **Expansão de Perfis de Iniciais:** Calibração de ROIs e cores de referência para Bulbasaur e Squirtle.
- [ ] **Busca por Nature Específica:** Leitura da *Nature* na aba *Trainer Memo* do *Summary* (para iniciais, presentes e encontros selvagens), encerrando ao encontrar uma das *Natures* desejadas.
- [ ] **Treinamento de EVs Automatizado:** Ciclo de batalha em rotas fixas com leitura da caixa de derrota/XP, cálculo automático de KOs necessários (considerando *Macho Brace* e *Pokérus*) e parada exata ao atingir a meta (ex.: `252` EVs).

### Fase 3 — Interface & Modos de Exibição
- [ ] **Tela de Seleção (Launcher):** Interface inicial para escolher o jogo, a rotina, os parâmetros da tarefa, o hardware (`Dry-Run` vs `Pico COMx`) e o modo de visualização.
- [ ] **Modo Compacto (HUD Nativo):** Janela minimizável exibindo apenas o vídeo do Switch com as informações e ROIs sobrepostas na tela.
- [ ] **Modo Dashboard Estilizado:** Interface visual completa com sprite do alvo, contadores em tempo real, histórico de tentativas/Natures e controles de Pausa/Parada.

### Fase 4 — Streaming & Gravação (OBS Studio)
- [ ] **Exportador de Métricas:** Atualização atômica em tempo real de arquivos `.txt` (`Texto GDI+`) e `state.json` (tentativas, cronômetro, ritmo de resets/hora e probabilidade acumulada).
- [ ] **Overlay Transparente:** Layout HTML/CSS para *Browser Source* no OBS Studio com moldura calibrada e alerta visual de *shiny*.
- [ ] **Replay Buffer de Vídeo:** Gravação circular em memória salvando automaticamente um clipe `.mp4` no momento em que um *shiny* for detectado.

### Fase 5 — Expansão para Outros Jogos
- [ ] **Pokémon Sword & Shield:** Detecção por *time-delta* em encontros estáticos/selvagens, Dynamax Adventures e ciclo de ovos (Método Masuda).
- [ ] **Pokémon Scarlet & Violet:** Automação de piquenique/ovos (Método Masuda), Mass Outbreaks (*Let's Go*) e *Mass Release* de Boxes.

---

## Licença

MIT