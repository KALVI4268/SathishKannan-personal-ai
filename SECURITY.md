# Security and Privacy

## Phase 1 controls

- The FastAPI server binds to `127.0.0.1` by default.
- Ollama is expected at `127.0.0.1:11434`; no cloud provider is configured.
- The interface has no external CDN or tracking resources.
- Settings are stored locally in `data/settings.json`.
- No passwords, API keys, or credentials are stored by Phase 1.
- Model downloads require explicit owner confirmation.
- Catalog downloads are restricted to small Phase 1 models and checked against total RAM.
- Model deletion requires explicit owner confirmation.
- Document access is restricted to `data/documents`.
- Coding writes and deletes require confirmation and backups; restricted paths include `.git`, `.venv`, `data`, and dependency caches.
- Commands require confirmation and an allowlist; shell operators and Git writes are blocked.
- Research is read-only and limited to public HTTP/HTTPS pages; private, loopback, link-local, reserved, and multicast addresses are blocked.
- Webpage content is untrusted and is never executed or sent to private memory without approval.
- Autonomous tools remain disabled until their phases.
- Model output is treated as untrusted text and is never executed.

## Safe use

Do not expose port `8765` or Ollama port `11434` to other computers or the internet. Do not change the launch script to bind to `0.0.0.0`. Keep the computer and Ollama installation under the owner's control.

Small models can hallucinate. Verify important mathematical, medical, legal, financial, and educational information independently. Tamil and Hindi quality may be limited with the recommended small models.

## Prompt injection

Model output and user-provided content must not be treated as commands. Phase 1 does not connect model output to tools, so injected instructions cannot directly execute actions. Future phases must require owner approval before sensitive actions and must isolate untrusted content.

## Data control

Settings, conversations, memories, knowledge, documents, and workspace backups are stored locally. The application does not silently send private information to an external service. Ollama model downloads require internet access, but chat itself can operate offline after installation.

## Future requirements

Later phases must add owner authentication if the interface is ever exposed beyond loopback, encrypted credential storage, file-access restrictions, command approval, activity logs, backup recovery, and network controls. Never store credentials in source code.
