import logging
import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Protocol

import ffmpeg
import uvicorn
from fastapi import FastAPI, File, HTTPException, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from api.config import Config

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "web"

ALLOWED_AUDIO_CONTENT_TYPES = {
    "audio/webm",
    "audio/wav",
    "audio/x-wav",
    "audio/mpeg",
    "audio/mp3",
    "audio/ogg",
    "audio/mp4",
    "audio/x-m4a",
    "application/octet-stream",
}

ALLOWED_AUDIO_SUFFIXES = {".webm", ".wav", ".mp3", ".ogg", ".m4a", ".mp4"}


class ModelService(Protocol):
    def transcribe(self, wav_file_path: str) -> str:
        ...

    def chat(self, query: str) -> str:
        ...


class HealthResponse(BaseModel):
    result: bool
    models_loaded: bool


class AudioTextResponse(BaseModel):
    success: bool
    transcript: str


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)


class ChatResponse(BaseModel):
    success: bool
    reply: str


def _validate_audio_upload(file: UploadFile, payload: bytes, max_upload_size_mb: int) -> str:
    max_upload_size_bytes = max_upload_size_mb * 1024 * 1024
    if not payload:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(payload) > max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Audio file exceeds the {max_upload_size_mb} MB upload limit.",
        )
    suffix = Path(file.filename or "recording.webm").suffix.lower() or ".webm"
    content_type = (file.content_type or "").lower()
    if suffix not in ALLOWED_AUDIO_SUFFIXES and content_type not in ALLOWED_AUDIO_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported audio type: {file.content_type or suffix}",
        )
    return suffix if suffix in ALLOWED_AUDIO_SUFFIXES else ".webm"


def _convert_to_wav(input_path: str, output_path: str) -> None:
    try:
        (
            ffmpeg.input(input_path)
            .output(output_path, ac=1, ar=16000)
            .overwrite_output()
            .run(capture_stdout=True, capture_stderr=True)
        )
    except ffmpeg.Error as exc:
        ffmpeg_message = exc.stderr.decode("utf-8", errors="ignore").strip()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ffmpeg_message or "Audio conversion failed.",
        ) from exc


def _load_model(config: Config) -> ModelService:
    # Imported lazily so the API (and its tests) can start without torch installed.
    from api.model import Model

    return Model(config)


def _get_model_service(request: Request) -> ModelService:
    model_service = getattr(request.app.state, "model", None)
    if model_service is None:
        try:
            model_service = _load_model(request.app.state.config)
            request.app.state.model = model_service
        except Exception as exc:
            logger.exception("Model initialization failed")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Model initialization failed.",
            ) from exc
    return model_service


def create_app(config: Config | None = None, model_service: ModelService | None = None) -> FastAPI:
    app_config = config or Config()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.config = app_config
        app.state.model = model_service
        if app.state.model is None and app_config.preload_models:
            try:
                app.state.model = _load_model(app_config)
            except Exception:
                logger.exception("Model preload failed; falling back to lazy initialization")
                app.state.model = None
        yield
        app.state.model = None

    app = FastAPI(lifespan=lifespan)
    app.mount("/web", StaticFiles(directory=WEB_DIR), name="web")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_config.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    @app.get("/", include_in_schema=False)
    def root() -> FileResponse:
        return FileResponse(WEB_DIR / "index.html")

    @app.get("/health", response_model=HealthResponse)
    def health(request: Request) -> HealthResponse:
        return HealthResponse(
            result=True,
            models_loaded=getattr(request.app.state, "model", None) is not None,
        )

    @app.post("/audio-text", response_model=AudioTextResponse)
    async def audio_to_text(request: Request, file: UploadFile = File(...)) -> AudioTextResponse:
        payload = await file.read()
        suffix = _validate_audio_upload(file, payload, request.app.state.config.max_upload_size_mb)
        temp_input_path = ""
        wav_file_path = ""
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
                temp_file.write(payload)
                temp_input_path = temp_file.name
            wav_file_path = str(Path(temp_input_path).with_suffix(".wav"))
            _convert_to_wav(temp_input_path, wav_file_path)
            transcript = _get_model_service(request).transcribe(wav_file_path)
            return AudioTextResponse(success=True, transcript=transcript)
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("Audio transcription failed")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Audio transcription failed.",
            ) from exc
        finally:
            for file_path in (temp_input_path, wav_file_path):
                if file_path and os.path.exists(file_path):
                    os.remove(file_path)

    @app.post("/chat", response_model=ChatResponse)
    async def chat(request: Request, payload: ChatRequest) -> ChatResponse:
        try:
            reply = _get_model_service(request).chat(payload.query)
            if not reply:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Chat model returned an empty response.",
                )
            return ChatResponse(success=True, reply=reply)
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("Chat request failed")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Chat generation failed.",
            ) from exc

    return app


app = create_app()

if __name__ == "__main__":
    config = Config()
    uvicorn.run(
        app,
        host=config.host,
        port=config.port,
        log_level=config.log_level,
    )
