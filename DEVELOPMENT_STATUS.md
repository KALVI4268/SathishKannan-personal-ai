# Development Status

## Completed phases

### Phase 1: local LLM and chat

- Hardware detection for platform, CPU, RAM, Windows GPU, and disk.
- Hardware-aware model and context recommendations.
- Local FastAPI backend bound to loopback.
- Ollama connectivity, installed-model listing, streaming chat, confirmed pulls, and confirmed deletes.
- Offline HTML/CSS/JavaScript chat interface with streaming responses and stop control.
- Safe Markdown rendering for assistant messages with HTML escaping.
- Copy response button for assistant messages.
- Fast, Balanced, Deep Thinking, Research, Coding, and Agent planning prompt modes.
- Configurable AI identity, language, model, context, response length, personality, and system instructions.
- Local settings persistence in `data/settings.json`.
- Windows installation, launch, and test scripts.
- User manual, security documentation, troubleshooting guide, and license summary.

### Phase 2: memory and knowledge

- SQLite database at `data/personal_ai.db`.
- Persistent conversations and messages with history, open, and delete controls.
- Editable, searchable, deletable, and exportable personal memory.
- Editable and searchable local knowledge base.
- Lightweight Unicode-aware TF-IDF retrieval for Tamil, Hindi, and English.
- Optional RAG context in chat with untrusted-content instructions.
- History, Memory, and Knowledge interface panels.

### Phase 3: documents

- Restricted local document service under `data/documents`.
- PDF, DOCX, XLSX, CSV, TXT, Markdown, JSON, source-code, image, and ZIP handling.
- Optional OCR through `requirements-ocr.txt` and a local Tesseract installation.
- Deterministic summaries, file search, batch processing, and duplicate detection.
- Question parsing with answer validation as 1, 2, 3, or 4.
- Excel generation and PDF image extraction.
- Files interface panel.
- Direct PDF/image upload with local file picker, safe filenames, type checks, and 10 MB limit.

### Phase 4: coding workspace

- Restricted source-file listing and reading.
- Unified diff previews before changes.
- Confirmed writes and deletes with timestamped backups.
- Approved command allowlist for tests, compilation, and read-only Git operations.
- Coding interface panel with load, preview, write, delete, and command controls.

### Phase 5: tasks and automation

- Persistent tasks with pending, running, paused, completed, failed, retry, cancel, and resume controls.
- Owner approval required for every task step.
- Persistent checkpoints and activity logs.
- Owner-approved schedules with visible status and start/stop/run-due controls.
- Tasks and Automation interface panel.

### Phase 6: web research

- Public HTTP/HTTPS research with SSRF and private-network blocking.
- Redirect validation, page-size limits, and untrusted-content handling.
- Source titles, URLs, retrieval times, publication-date reporting, and verification labels.
- Extractive summaries with AI-generated-analysis disclaimers.
- Research interface panel.

### Phase 8: voice and vision

- Optional TTS, Vosk STT, OCR, and local vision-model analysis services.
- Restricted media paths and owner confirmation for audio/vision actions.
- Media interface panel and optional dependency templates.

### Phase 9: evaluation and research

- Evaluation dataset metrics, feedback, research logs, and resource checks.
- Optional LoRA fine-tuning script with explicit confirmation and resource gates.
- Research + owner-approval self-improvement proposals; code/model changes require manual review.
- Evaluation interface panel.

### Autonomy batch 1

- GitHub Actions CI workflow for tests on pushes and pull requests.
- Automated daily backups with confirmed restore and safe path validation.
- Security headers and local API activity logging.
- BM25-based lightweight retrieval improvement.
- Backups and activity interface panel.

### Autonomy batch 2

- Rule-based autonomous task planner with safe command and manual steps.
- Auto plan button in the Tasks interface; every execution step still requires owner approval.

### Autonomy batch 3

- Owner-confirmed scheduled research jobs with persistent SQLite storage and interval controls.
- Automatic public-web research runs save local Markdown reports with sources, verification labels, and disclaimers.
- Research schedules, run-now, delete, and saved-report viewing in the Research interface panel.
- Report files use validated names; path traversal is blocked. Reports stay on the local machine.

### Autonomy batch 4

- Self-improvement loop analyzes low-rated or corrected feedback and drafts knowledge proposals or research insights.
- Drafts are deduplicated per feedback item; proposals remain pending until owner approval.
- Manual run, owner-confirmed automatic start/stop, and loop status in the Evaluation interface panel.
- The loop never applies code or model changes; those always require manual review.

### Autonomy batch 5

- Safe voice command mode with an allowlist of local actions: page navigation, theme switching, new chat, status summary, backup, and tests.
- English and Tamil command keywords; unrecognized commands are rejected.
- Backup and test actions always require owner confirmation; arbitrary shell commands and folder opening are never supported.
- Browser microphone recording encoded as WAV, uploaded for local Vosk transcription, then executed as a voice command.
- Voice command controls in the Media interface panel.

### Autonomy batch 6

- Read-only Git status, diff stat, and log in the Coding interface panel.
- Owner-confirmed branch creation and commits limited to explicit workspace file paths.
- Direct commits to main/master are blocked; generated directories and path escapes are rejected.
- Push remains manual; no automatic push, pull, or remote mutation.

### Image generation and autonomous dashboard

- Offline local generative art (Pillow) with art, gradient, circles, and stripes styles; images save under `data/media/images`.
- Optional external AI image generation stays disabled by default; it requires a Settings opt-in and per-generation owner confirmation because prompts leave the computer.
- Generated image gallery in the Media interface panel with validated file names and a 10 MB limit.
- Autonomous dashboard panel with live local status, automatic 30 second refresh, and owner-saved Markdown snapshots under `data/dashboard`.

### Math workspace and natural images

- Offline KaTeX rendering (vendored under `app/static/vendor/katex`): `$...$` inline and `$$...$$` block math in chat messages, with code spans and code blocks protected.
- Math interface panel: LaTeX editor with live preview, display mode, and copy LaTeX control.
- Photo to LaTeX through the optional pix2tex package (`requirements-math.txt`), disabled by default and gated behind a 16 GB RAM recommendation; typing and rendering work without it.
- Settings checkbox to enable external AI image generation for natural or photorealistic images; each generation still requires owner confirmation because prompts leave the computer.

### UI/UX refresh and PDF rendering

- Sidebar navigation grouped into Conversation, Tools, Knowledge, and System sections with icons and gradient active states.
- Chat composer quick-actions plus menu for upload PDF, new chat, math workspace, image generation, voice commands, and dashboard.
- Colorful professional refresh: gradient brand, title, badges, buttons, card hover effects, and assistant bubble accents in light and dark themes.
- Parsed questions render as a formatted table with options and answers in the Files panel.
- PDF embedded images can be extracted and viewed in a local gallery through a validated image-serving endpoint that blocks path escapes and non-image files.
- Exam PDF question extraction with answers: `Q.n`/`Ans`/option formats are parsed, and correct options are detected from green text colors through pdfplumber. Verified on a real RRB NTPC paper: 97 of 100 questions extracted with answers, 3 image-based questions skipped, and spot-checked answers matched the mathematics.

### Chat-integrated tools

- Chat commands: `/image <prompt>` generates an image and shows it inside the conversation, and `/math <latex>` renders KaTeX inside the conversation.
- Commands persist to the conversation through a new messages append endpoint, and assistant messages support safe local `/api/` image markdown.

### Professional UI audit

- Math preview uses a dedicated container without the fixed-height scrollbox, and KaTeX sizes use higher-specificity rules so the vendored stylesheet cannot shrink rendered formulas.
- A global math size slider (100 to 220 percent) in the Math panel persists in local storage and adjusts rendering in chat and the Math panel alike.
- The pix2tex-disabled photo-to-LaTeX message now appears as info with hardware guidance instead of an error.
- Thin themed scrollbars, visible focus outlines, button press feedback, placeholder colors, zebra question-table rows, rounded gallery images, and reduced-motion support.

### Layout and sidebar audit

- Page scrolling is locked so the left sidebar and right content no longer scroll together; each region scrolls independently.
- The sidebar is fixed with only the navigation scrolling internally, while the brand, search, and footer stay visible.
- The sidebar is more compact, and a search box with a magnifier icon filters menu items instantly, including group labels.
- Dark mode and collapse controls are compact icon buttons at the top of the sidebar, with the theme icon reflecting the current mode; only the Ollama status remains in the footer.

### Voice typing in chat

- A microphone icon button in the chat composer starts browser speech recognition, converts speech to text directly into the message input, and supports Tamil, English, and Hindi with a language selector that follows the configured app language.
- Send and stop controls are icon buttons, and the recording state is highlighted; browsers without speech recognition fall back to guidance for Chrome/Edge or the offline Vosk transcription in the Media panel.

### Composer redesign and generation safeguards

- The composer is now a single rounded message box with quick actions, microphone, send, and stop icons inside it; model, mode, memory, and voice-language selectors were removed from the composer and remain in Settings.
- Chat automatically uses the configured default model with fallback to an installed model, automatically retrieves relevant memory context, and auto-detects the voice language from the spoken script with one restart on mismatch.
- Repetition is controlled with Ollama repeat, frequency, and presence penalties plus a streaming guard that stops generation when a short token cycle repeats, addressing small-model looping responses.

## Remaining work

- Windows compatibility: coding workspace API responses now use forward-slash relative paths on all platforms, fixing Windows path separator test failures.

- Phase 7 remains excluded by owner.
- Real voice/vision hardware verification and actual LoRA training require the owner's approved environment.

## Known issues and limitations

- Markdown rendering and attachments are not implemented yet.
- Real TTS/STT/OCR/vision inference and actual LoRA training were not run in the development sandbox.
- Optional OCR requires the Tesseract executable and language data; it was not run in the sandbox.
- Small models can hallucinate and have limited Tamil/Hindi quality.
- Real Ollama inference and model downloads have not been run in the development sandbox.
- GPU detection currently supports Windows through PowerShell CIM.
- Self-improvement will propose research/feedback changes but will not apply code or model changes without owner approval.
- Full unrestricted autonomy is not implemented; sensitive actions require owner approval.

## Test results

- `python -m pytest -q`: **112 passed, 1 warning in 4.52s**. The warning is a Starlette TestClient deprecation notice, not a test failure.
- Python `compileall`, JavaScript `node --check`, and Markdown safety smoke test: passed.
- Phase 1 loopback smoke test passed for `/`, `/api/health`, and `/api/hardware`.
- Windows batch scripts and real Ollama model inference were not run in the Linux development sandbox.

## Next steps

1. On the owner's Windows computer, verify Phases 1 through 9 with approved software, optional media dependencies, and model downloads.
2. Run actual LoRA training only on hardware that passes the resource checks and with owner approval.
3. Kalvi Natham integration remains separate as requested.
