# Audio Chatbot

Audio Chatbot is a small full-stack demo that lets you speak or type to a browser UI, transcribes recorded audio with Whisper, and generates chatbot replies with TinyLlama through a FastAPI backend.

It is built for local experimentation and rapid prototyping rather than production hardening. The app serves a simple web interface, exposes a small HTTP API, and can run either directly on your machine or inside Docker.

## What It Does

- Records audio in the browser with the MediaRecorder API.
- Converts recorded `.webm` audio to `.wav` with `ffmpeg` on the server.
- Transcribes audio with the Hugging Face Whisper pipeline.
- Sends typed or transcribed text to a TinyLlama chat model.
- Serves a minimal web chat interface from the FastAPI app.
- Includes Docker and Docker Compose support for containerized startup.
- Uses environment-driven configuration for models, host, CORS, and upload limits.
- Includes API tests with a fake model service so core behavior can be verified without downloading models.

## Stack

- Backend: FastAPI, Uvicorn
- Models: Hugging Face Transformers pipelines
- Speech-to-text: `openai/whisper-tiny`
- Chat model: `TinyLlama/TinyLlama-1.1B-Chat-v1.0`
- Audio conversion: `ffmpeg`
- Frontend: vanilla HTML, CSS, and JavaScript
- Containerization: Docker, Docker Compose

## How It Works

1. The browser records audio and sends it to `POST /audio-text`.
2. The backend stores the upload as a temporary `.webm` file.
3. `ffmpeg` converts that file to `.wav`.
4. Whisper transcribes the audio into text.
5. The UI places the transcript into the text box.
6. The browser sends the final prompt to `POST /chat`.
7. TinyLlama generates a response and the UI renders it in the chat window.

## Project Structure

```text
audio-chatbot/
|-- api/
|   |-- config.py      # App and model configuration
|   |-- main.py        # FastAPI app and API routes
|   `-- model.py       # Whisper and TinyLlama pipeline setup
|-- web/
|   |-- index.html     # Browser UI
|   |-- script.js      # Recording, API calls, message rendering
|   `-- styles.css     # App styling
|-- Dockerfile
|-- docker-compose.yml
|-- .env.example
|-- tests/
|   `-- test_api.py    # API tests using a fake model service
|-- requirements.txt
`-- README.md
```

## Prerequisites

For local development:

- Python 3.10 or newer
- `ffmpeg` installed and available on `PATH`
- Enough RAM or VRAM to load both Hugging Face pipelines
- Internet access on first run to download model weights from Hugging Face

Optional:

- Docker and Docker Compose

## Local Setup

### 1. Create and activate a virtual environment

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

macOS or Linux:

```bash
python -m venv .venv
source .venv/bin/activate
```

### 2. Install Python dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Install `ffmpeg`

The backend uses `ffmpeg` to convert uploaded browser audio before transcription. If `ffmpeg` is missing, `POST /audio-text` will fail.

Examples:

- Windows: install via `winget`, `choco`, or download from the official FFmpeg builds
- macOS: `brew install ffmpeg`
- Ubuntu or Debian: `sudo apt-get install ffmpeg`

### 4. Start the app

```bash
uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload
```

Then open:

```text
http://127.0.0.1:8000/
```

## Docker

Build and run with Docker Compose:

```bash
docker compose up --build
```

The app will be available at:

```text
http://127.0.0.1:8000/
```

Notes:

- The image installs `ffmpeg` for you.
- Model downloads still happen on first startup unless cached in the image or mounted volume.
- Docker Compose mounts a persistent Hugging Face cache volume.
- The current compose file is CPU-oriented and does not add GPU configuration.

## Using the App

### Voice flow

1. Open the app in your browser.
2. Allow microphone access when prompted.
3. Click `Record` and speak.
4. Click the button again to stop recording.
5. Wait for the transcription to appear in the text area.
6. Click `Send` to generate a chatbot response.

### Text flow

1. Type a message into the text area.
2. Click `Send`.
3. Read the model response in the chat area.

## API Reference

### `GET /`

Serves the browser UI from `web/index.html`.

### `GET /health`

Health check endpoint.

Example response:

```json
{
	"result": true,
	"models_loaded": true
}
```

### `POST /audio-text`

Accepts an uploaded audio file as multipart form data.

Request:

- Field name: `file`
- Expected browser format: `.webm`

Success response:

```json
{
	"success": true,
	"transcript": "transcribed text"
}
```

Error response:

```json
{
	"detail": "error details"
}
```

### `POST /chat`

Accepts a JSON body with a user prompt.

Request:

```json
{
	"query": "Hello"
}
```

Response shape:

```json
{
	"success": true,
	"reply": "Hello from the chatbot"
}
```

## Configuration

Default settings live in `api/config.py` and can be overridden with environment variables or a local `.env` file if you load one yourself:

- Host: `127.0.0.1`
- Port: `8000`
- Speech model: `openai/whisper-tiny`
- Chat model: `TinyLlama/TinyLlama-1.1B-Chat-v1.0`
- Upload size limit: `10 MB`
- Model preload: enabled

Useful variables:

- `HOST`
- `PORT`
- `LOG_LEVEL`
- `CORS_ORIGINS`
- `AUDIO_TEXT_MODEL_ID`
- `CHAT_MODEL_ID`
- `MODEL_DEVICE`
- `MODEL_DTYPE`
- `PRELOAD_MODELS`
- `MAX_UPLOAD_SIZE_MB`
- `CHAT_MAX_NEW_TOKENS`

An example configuration file is included at `.env.example`.

The model pipelines are initialized through the app lifespan in `api/main.py`. If preload fails, the app falls back to lazy initialization on the first request.

## Running Tests

```bash
pytest
```

The tests use a fake model service and patch audio conversion so they run without downloading Whisper or TinyLlama weights.

## Important Notes and Limitations

- Both model pipelines are loaded at startup, so boot time can be slow on first run.
- The first run downloads model artifacts from Hugging Face.
- CPU-only chat inference with TinyLlama can still be slow.
- There is no authentication, rate limiting, or persistence layer.
- The app does not yet implement text-to-speech.

## Troubleshooting

### `ffmpeg` errors during transcription

Make sure `ffmpeg` is installed and available on your system `PATH`.

### First startup is very slow

That is expected if the models are being downloaded for the first time.

### Microphone recording does not work

- Confirm your browser granted microphone permission.
- Check whether another application is locking the microphone.
- Use `http://127.0.0.1:8000/` locally instead of opening the HTML file directly.

### Model crashes or runs out of memory

Try a machine with more RAM or VRAM, or adjust the pipeline configuration in `api/model.py` and environment variables to use lighter settings.

## Development Ideas

- Replace the placeholder `POST /text-audio` route with real text-to-speech.
- Add environment-based configuration.
- Stream chat responses instead of waiting for full completion.
- Persist conversation history.
- Add tests for API routes and model wrappers.
- Make the frontend API base URL configurable.

## License

No license file is currently included in this repository. Add one if you plan to distribute the project publicly.
