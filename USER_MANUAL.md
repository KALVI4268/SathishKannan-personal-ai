# Sathish AI User Manual

## Before first use

Install Python 3.10+, Ollama, and the project dependencies. Run `scripts\install_windows.bat`, then `scripts\launch_windows.bat`. Open the local address shown by the launch script.

## First conversation

1. Open **Models**.
2. Review the detected RAM and recommended model.
3. Select **Download** for the recommended model and approve the download.
4. Wait until the download finishes.
5. Open **Chat**, select the installed model, and type a message.

## Chat controls

- **Enter** sends a message.
- **Shift+Enter** starts a new line.
- **Stop** cancels the current generation.
- **New Chat** starts a new conversation; previous conversations remain in **History**.
- **Use memory** enables optional retrieval from local memories and knowledge.
- The model selector lists only installed models.
- The mode selector changes the system prompt and inference limits.

Conversations are saved in SQLite. Open **History** to reopen or delete them.

## Modes

- **Fast:** shortest direct answers.
- **Balanced:** clear answers with moderate detail.
- **Deep Thinking:** step-by-step reasoning and assumption checks.
- **Research:** separates facts from uncertainty and never invents citations.
- **Coding:** focuses on code correctness, edge cases, and tests.
- **Agent planning:** produces a plan only; Phase 1 cannot execute actions.

## Models

The catalog contains small quantized models supported by Ollama. The application checks total RAM before allowing a catalog download. Downloads and deletions always ask for confirmation.

Do not download large models on an 8 GB computer. If responses become slow or the computer slows down, use a smaller model, reduce the context length, close other applications, or stop generation.

## Documents

Open **Files** and choose **Upload PDF or image from your computer** to select a local file directly. Uploads are limited to PDF and image types up to 10 MB and are stored under `data/documents/uploads`. You can also place files in `data/documents` and use a relative path such as `note.pdf` or `.` for a batch folder. OCR is optional and requires the separate OCR dependencies and Tesseract. Summaries and question parsing run locally. Question answers must be 1, 2, 3, or 4.

## Coding workspace

Open **Coding** and enter a restricted source path. Use **Preview diff** before writing. Writes and deletes require confirmation and create backups under `data/backups`. Only approved test, compile, and read-only Git commands can run; tests may execute project code, so review them first.

## Tasks and automation

Open **Tasks** to create a plan or use **Auto plan** for safe rule-based planning. Each step requires your approval and saves a checkpoint. Pause, resume, retry, or cancel anytime. Schedules only run commands you explicitly approved; the laptop and application must be running for scheduled work.

## Web research

Open **Research** and enter a query or public URL. The module blocks private and local networks and never sends private files, credentials, or memory. Sources include retrieval time and verification labels. Summaries are AI-generated and important claims still need independent verification.

## Media and evaluation

Open **Media** for optional TTS, STT, OCR, and approved local vision analysis. Install `requirements-media.txt` and the required engines/models first. Open **Evaluation** to run metrics, check resources, and review improvement proposals. Memory/knowledge proposals apply only after your approval; code/model proposals require manual review. Actual LoRA training uses `scripts/finetune_lora.py` with `--confirm` and suitable resources.

## Backups and activity

Open **Backups** to create a backup manually, restore a backup with confirmation, or view local API activity logs. Daily automated backups run while the application is running. Restore operations overwrite current data and always require your confirmation.

## Settings

Settings are saved in `data/settings.json`.

- **AI name:** changes the displayed identity.
- **Owner name:** personalizes the welcome screen.
- **Language:** automatic detection, English, Tamil, or Hindi.
- **Default model:** used for new chats unless another installed model is selected.
- **Context length:** larger values use more memory and usually reduce speed.
- **Response length:** short, medium, or long.
- **Personality and system instructions:** owner-controlled behavior preferences.

## Hardware panel

The Hardware page reports total and available RAM, logical CPU count, detected Windows GPUs, disk space, and recommended model/context values. GPU detection uses Windows CIM through PowerShell.

## Language support

The interface accepts Tamil Unicode, English, and Hindi. Very small models have limited multilingual quality. Review important Tamil or Hindi answers carefully.

## Backup

Copy the `data/` folder to a safe location to back up settings, conversations, memories, and knowledge. The Memory panel can also export `memory-backup.json`.

## Stopping the application

Close the **Sathish AI Server** window. Ollama can remain running for future use or be closed from its own icon or terminal.
