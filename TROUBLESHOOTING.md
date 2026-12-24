# Troubleshooting Guide

## Ollama is not running

The Models page reports that Ollama is not running. Start Ollama from the Windows Start menu or open a terminal and run:

```bat
ollama serve
```

Then refresh the Models page.

## Model is not installed

The chat API rejects messages when the selected model is absent. Open **Models**, download an installed catalog model with confirmation, and select it again.

## Responses are very slow

CPU inference is expected to be slow on an Intel Core i3. Use `qwen2.5:0.5b` or `smollm2:360m`, reduce the context length to 1024, use Fast mode, and close memory-heavy applications.

## Computer becomes slow or runs out of memory

Stop generation, close other applications, delete an unused model from the Models page, and restart Ollama. Do not download larger models on an 8 GB system.

## Tamil or Hindi answers are poor

Very small models have limited multilingual quality. Try a larger model only when RAM permits, review answers carefully, and treat incorrect output as a model limitation rather than verified information.

## Port 8765 is already in use

Close another instance of the application or change the port in `scripts\launch_windows.bat` and open the matching local address.

## The browser cannot connect

Confirm that the server window is running and that the address is `http://127.0.0.1:8765`. Do not use a LAN IP or public tunnel.

## Offline chat does not work

Chat requires both Ollama and an installed model. Internet access is needed only for the initial Ollama, Python dependency, or model downloads.

## Settings appear reset

The application falls back to defaults if `data/settings.json` is missing, unreadable, or invalid. Back up this file before manual editing. Use the Settings page instead of editing JSON when possible.
