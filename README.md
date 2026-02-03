<div align="center">
  <h1>Vibe ASR</h1>
  <p>Voice-first streaming speech-to-text for macOS, powered by Doubao (Volcengine) WebSocket ASR.</p>
  <p>Build, write, and <strong>vibe code</strong> with your voice — see text live, copy on finish.</p>
  <p>
    <img alt="python" src="https://img.shields.io/badge/python-3.9%2B-3776AB?logo=python&logoColor=white" />
    <img alt="platform" src="https://img.shields.io/badge/platform-macOS-111827?logo=apple&logoColor=white" />
    <img alt="license" src="https://img.shields.io/badge/license-MIT-16a34a" />
    <img alt="websocket" src="https://img.shields.io/badge/WebSocket-streaming-0ea5e9" />
  </p>
</div>

> This is an **unofficial** client. It is not affiliated with Volcengine or Doubao.

[中文说明](README.zh-CN.md)

## Why “Vibe Coding”
When you want to stay in flow, typing becomes the bottleneck—especially while collaborating with AI.  
**Goal:** use voice to communicate ideas faster, keep context intact, and let AI respond sooner so your project moves forward quicker.

Vibe ASR enables **voice-first coding and writing**:
- Speak your thoughts while coding, planning, or prompting AI.
- See live text as you talk (confidence + quick corrections).
- Copy final text instantly into your editor or chat.

## Features
- One-click Start / Stop recording
- Real-time partial transcription in a compact window
- Final text auto-copied to clipboard
- Simple `.env` configuration (or first-run setup UI)
- Stable **window-only** hotkey (avoids macOS global hotkey crashes)

## Quick Start
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

Or double-click on macOS:
```bash
chmod +x start.command
./start.command
```

On first run, a setup window will ask for credentials and write them to `.env`.

## Configuration
Create a `.env` file (see `.env.example`):

- `VOLC_APP_KEY` (required)
- `VOLC_ACCESS_KEY` (required)
- `VOLC_SECRET_KEY` (optional)
- `VOLC_RESOURCE_ID` (required)
- `VOLC_WS_URL` (optional, default provided)
- `ASR_UID` (optional user identifier)

## How to obtain keys (high-level)
1. Log in to Volcengine Console and enable **Doubao Speech / ASR**.
2. Create an application to get an **App Key**.
3. Create **Access Key** in the Access/Key management section.
4. Find your **Resource ID** in the product/plan you purchased.

(Exact menu names can change. If you get stuck, check the official docs/console help.)

## How it works (short)
- Captures mic audio (16kHz PCM)
- Streams audio via WebSocket
- Displays partial results in the window
- Copies final text to clipboard on completion

## Preview
Add your screenshot or GIF here to increase stars and clarity.

```
assets/demo.gif
```

## Project Structure
```
.
├── doubao_asr/        # Core client, audio, protocol, UI
├── run.py             # App entry
├── start.command      # macOS one-click launcher
├── requirements.txt
├── .env.example
└── README.md
```

## Troubleshooting
- **Microphone not working**: grant mic permission to Terminal or the app in macOS Settings.
- **WebSocket handshake failed**: re-check `VOLC_APP_KEY`, `VOLC_ACCESS_KEY`, `VOLC_RESOURCE_ID`, and `VOLC_WS_URL`.
- **No text shown**: keep the window focused; wait for partial/final results.

## License
MIT
