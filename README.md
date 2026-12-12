# Audio Chatbot

[![ci](https://github.com/siva-jega/audio_chatbot/actions/workflows/ci.yml/badge.svg)](https://github.com/siva-jega/audio_chatbot/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

**Talk to a local LLM with your voice.** The browser records your speech, the FastAPI backend transcribes it with Whisper, and TinyLlama answers. Everything runs on your own machine: no API keys, no cloud calls after the first model download.

![Audio Chatbot UI](docs/ui.png)

## Highlights

- **Speech-to-text → LLM pipeline** built on Hugging Face `transformers` pipelines (`openai/whisper-tiny` + `TinyLlama-1.1B-Chat`). You can swap either model with an environment variable.
- **Runs on GPU or CPU.** It detects CUDA automatically and uses fp16 on GPU and fp32 on CPU.
- **Hardened upload path.** It checks file size and type, converts with `ffmpeg` to 16 kHz mono WAV, cleans up temp files, and returns clear HTTP errors (400/413/415/503).
- **Fast, model-free tests.** A fake model service lets the whole API be tested in under a second without torch. A real `ffmpeg` conversion test runs too. CI runs on every push.
- **Docker-ready.** A compose file with a persistent Hugging Face cache and a health check.

## Architecture

```mermaid
flowchart LR
    B[Browser<br/>MediaRecorder] -- webm --> A[POST /audio-text]
    A --> F[ffmpeg<br/>16 kHz mono wav] --> W[Whisper<br/>speech-to-text]
    W -- transcript --> B
    B -- text --> C[POST /chat] --> L[TinyLlama<br/>chat model] -- reply --> B
```

Models load once at startup (`PRELOAD_MODELS=true`). If loading fails, the API still starts and retries lazily on the first request.

## Quick start

Requirements: Python 3.10+ and `ffmpeg` on your `PATH` (`winget install ffmpeg`, `brew install ffmpeg` or `sudo apt-get install ffmpeg`).

```bash
git clone https://github.com/siva-jega/audio_chatbot && cd audio_chatbot
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000/>, allow microphone access, click **Record**, speak, click again to stop, then **Send**.

The first start downloads about 2.5 GB of model weights from Hugging Face. On CPU, replies take a few seconds. A CUDA GPU makes them much faster.

### Docker

```bash
docker compose up --build
```

The app is served at <http://127.0.0.1:8000/>. Model weights are cached in the `huggingface-cache` volume, so later starts are fast. The image is CPU-only.

## API

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/` | | Web UI |
| GET | `/health` | | `{"result": true, "models_loaded": true}` |
| POST | `/audio-text` | multipart `file` (webm, wav, mp3, ogg, m4a, mp4; max 10 MB) | `{"success": true, "transcript": "..."}` |
| POST | `/chat` | `{"query": "Hello"}` (1–2000 chars) | `{"success": true, "reply": "..."}` |

Interactive docs are at <http://127.0.0.1:8000/docs>.

## Configuration

All settings are environment variables (see [`.env.example`](.env.example) and [`api/config.py`](api/config.py)):

| Variable | Default | Purpose |
|---|---|---|
| `AUDIO_TEXT_MODEL_ID` | `openai/whisper-tiny` | Speech-to-text model |
| `CHAT_MODEL_ID` | `TinyLlama/TinyLlama-1.1B-Chat-v1.0` | Chat model |
| `MODEL_DEVICE` | `auto` | `auto`, `cpu` or `cuda` |
| `MODEL_DTYPE` | `auto` | `auto`, `float32`, `float16`, `bfloat16` |
| `PRELOAD_MODELS` | `true` | Load models at startup instead of on first request |
| `MAX_UPLOAD_SIZE_MB` | `10` | Audio upload limit |
| `CHAT_MAX_NEW_TOKENS` | `256` | Reply length cap |
| `CORS_ORIGINS` | `http://127.0.0.1:8000,http://localhost:8000` | Allowed origins |
| `HOST` / `PORT` / `LOG_LEVEL` | `127.0.0.1` / `8000` / `info` | Server settings for `python -m api.main` |

## Tests

```bash
pip install -r requirements-dev.txt   # no torch needed
ruff check api tests
pytest -q
```

The suite covers health, chat, validation errors, oversized and unsupported uploads, the web UI route, and a real `ffmpeg` webm → wav conversion.

## Project structure

```text
api/
  config.py     environment-driven settings
  main.py       FastAPI app, routes, upload validation, ffmpeg conversion
  model.py      Whisper + TinyLlama pipelines, device/dtype selection
web/            vanilla HTML/CSS/JS client (MediaRecorder)
tests/          API tests with a fake model + real ffmpeg conversion test
Dockerfile, docker-compose.yml, .github/workflows/ci.yml
```

## Limitations and next steps

- No authentication or rate limiting, so it's meant for local use.
- Replies aren't streamed yet. Server-sent events are the next step.
- No text-to-speech for replies yet.
- Conversation history isn't kept between messages.

## License

[MIT](LICENSE)
