# Aven — Local OS Agent for Windows (Early Alpha / WIP)

![Aven Command Dashboard and Orb](dashboard.png)

> **Status:** Active Development (Under Construction). The PySide6 Command Dashboard, floating system Orb HUD, and modular controller architecture are live; MCP server integration and multi-step OS workflows are currently in development.

Aven is a lightweight, privacy-first, open-source local AI agent for Windows. It connects local LLMs (such as Jan and Ollama) with system monitoring, quick desktop commands, and GUI automation—without locking users into cloud-only platforms or heavy Electron apps.

## Current Architecture
- `aven_app.py` — Main application launcher
- `aven_dashboard.py` — PySide6 Command Dashboard with live system monitor, module overview, and quick commands
- `ui/aven_ui.py` — Floating desktop Orb HUD displaying real-time CPU, RAM, and GPU telemetry
- `aven_controller.py` — Core routing layer between local LLM endpoints and OS tools
- `tools/apps.py` — Windows application launcher and OS automation utilities

## Quick Start

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt