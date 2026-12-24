# SathishKannan Personal AI

A private, local-first personal AI platform for owner Sathish Kannan. Phases 1 through 9 (excluding owner-excluded Phase 7) provide the local AI platform, including chat, memory, documents, coding, automation, research, optional voice/vision modules, model evaluation, LoRA fine-tuning research, and approval-based self-improvement.

## Architecture

The application uses:

- Python 3.10+ and FastAPI for a local backend.
- A lightweight HTML, CSS, and JavaScript interface with no external CDN dependencies.
- Ollama on `127.0.0.1:11434` for CPU inference with quantized GGUF models.
- Local JSON storage for settings in `data/settings.json`.
- SQLite storage for conversations, messages, memories, and knowledge in `data/personal_ai.db`.
- Restricted document storage in `data/documents`.
- Loopback-only access on `127.0.0.1:8765`.

The application does not call a commercial chat API. Ollama and the selected model must be installed before offline conversation works. Model downloads require explicit confirmation.

## Hardware profile

The recommended starting point for an Intel Core i3 with 8 GB RAM and no dedicated GPU is **Qwen 2.5 0.5B** with a **2048-token context**. Expect slow CPU responses and limited Tamil quality from very small models.

| Total RAM | Recommended model | Context | Minimum RAM check |
| --- | --- | --- | --- |
| Under 6 GB | SmolLM2 360M | 1024 | 4 GB |
| 6-11 GB | Qwen 2.5 0.5B | 2048 | 6 GB |
| 12-15 GB | Qwen 2.5 1.5B | 2048 | 12 GB |
| 16 GB or more | Qwen 2.5 3B | 4096 | 16 GB |

Hardware is detected before recommendations and downloads. The Phase 1 download API rejects catalog models whose minimum RAM requirement exceeds total system RAM.

## Windows installation

1. Install Python 3.10 or newer from [python.org](https://www.python.org/downloads/). Enable **Add Python to PATH** during installation.
2. Install [Ollama](https://ollama.com/download) for Windows.
3. Open Command Prompt in the project folder and run:

   ```bat
   scripts\install_windows.bat
   ```

4. Start Ollama if it is not already running, then launch the application:

   ```bat
   scripts\launch_windows.bat
   ```

5. Open [http://127.0.0.1:8765](http://127.0.0.1:8765).
6. Open **Models**, review the hardware recommendation, and download a model only after approval.

The launch script binds the server to `127.0.0.1`; do not change it to `0.0.0.0` or expose the port to other networks.

## Usage

- **Chat:** select an installed model and a mode, type a message, and press Enter. Shift+Enter inserts a new line. Use **Stop** to cancel generation. Assistant messages support safe Markdown rendering and include a **Copy** button. Enable **Use memory** for optional RAG retrieval.
- **History:** open or delete locally saved conversations.
- **Memory:** add, edit, search, delete, and export personal memory.
- **Knowledge:** add, edit, search, and delete local knowledge items.
- **Files:** directly upload PDF/images from your computer, process documents, run restricted batch jobs, search files, summarize text, and parse questions.
- **Coding:** list and read source files, preview diffs, write or delete with backups, and run approved commands.
- **Tasks:** auto-generate safe task plans, run steps with checkpoints, resume or cancel tasks, and manage owner-approved schedules.
- **Research:** search and read public pages with SSRF protection, verification labels, and citations.
- **Media:** optional TTS, STT, OCR, and approved local vision analysis.
- **Evaluation:** model metrics, feedback, resource checks, and owner-approved improvement proposals.
- **Backups:** create/restore local backups and view API activity logs. Daily automated backups are scheduled.
- **Models:** review installed models and the hardware-aware catalog. Download and delete actions require confirmation.
- **Settings:** customize the AI name, owner name, language, default model, context length, mode, response length, personality, and system instructions.
- **Hardware:** inspect detected RAM, CPU, GPU, disk, and recommendations.
- **New Chat:** starts a new conversation. Saved conversations are available in **History**.

Supported prompt modes are Fast, Balanced, Deep Thinking, Research, Coding, and Agent planning. Agent mode produces plans; execution tools require their phases and owner approval.

## Offline operation

After Ollama and a model are installed, chat works without internet access. The web interface loads all CSS and JavaScript locally. An internet connection is needed only to download Ollama, Python dependencies, or a model.

## Project structure

```text
app/
  main.py              FastAPI routes and prompt modes
  catalog.py           Model catalog and hardware recommendations
  config.py            Local settings storage
  database.py          SQLite conversations, memories, and knowledge
  documents.py         Restricted document processing and Excel output
  coding.py            Confirmed workspace file and command operations
  tasks.py             Persistent tasks, checkpoints, and schedules
  research.py          Public-web research and citation verification
  media.py             Optional voice, OCR, and vision services
  evaluation.py        Evaluation, feedback, and approval-based improvements
  search.py            Unicode-aware lightweight retrieval
  hardware.py          RAM, CPU, GPU, and disk detection
  ollama.py            Ollama API client and streaming
  schemas.py           Settings and request validation
  static/              Offline web interface
scripts/
  install_windows.bat
  launch_windows.bat
  run_tests_windows.bat
  finetune_lora.py     Optional confirmed LoRA training script
tests/                 Automated tests
config.example.json    Configuration template
requirements.txt       Runtime dependencies
requirements-ocr.txt   Optional OCR dependencies
requirements-media.txt Optional voice/vision dependencies
requirements-training.txt Optional LoRA training dependencies
DEVELOPMENT_STATUS.md  Phase status and known issues
USER_MANUAL.md         End-user guide
SECURITY.md            Privacy and safety controls
TROUBLESHOOTING.md     Common problems
LICENSES.md            Software and model licenses
```

## Tests

```bat
scripts\run_tests_windows.bat
```

Or, from an activated virtual environment:

```bat
python -m pytest -q
```

Tests do not download models or require Ollama.

## Backup and recovery

Back up the `data/` folder to preserve settings, conversations, memories, and knowledge. The Memory panel also exports a JSON backup. Reinstall dependencies with `scripts\install_windows.bat` if the virtual environment is damaged.

## Security and licenses

See [SECURITY.md](SECURITY.md) and [LICENSES.md](LICENSES.md). Document access is restricted to `data/documents`; coding access is restricted to source paths with backups and command approval. Task steps and schedules require owner approval. Research is read-only, public-web only, and blocks private networks. Media actions and improvement proposals require owner confirmation; code/model changes are never applied automatically. Model output must always be treated as untrusted text.

## Current limitations

- Advanced semantic search and automatic learning improvements are still planned.
- Optional OCR, TTS/STT, vision inference, and actual LoRA training require separate dependencies and suitable hardware; they were not run in the development sandbox.
- Small models can produce incorrect answers, especially in Tamil.
- Real model inference has not been verified in the development sandbox; see `DEVELOPMENT_STATUS.md`.
