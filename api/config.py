import os
from dataclasses import dataclass, field


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


@dataclass(slots=True)
class Config:
    host: str = field(default_factory=lambda: os.getenv("HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: _env_int("PORT", 8000))
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "info"))
    cors_origins_raw: str = field(
        default_factory=lambda: os.getenv(
            "CORS_ORIGINS",
            "http://127.0.0.1:8000,http://localhost:8000",
        )
    )
    audio_text_pipeline: str = field(
        default_factory=lambda: os.getenv("AUDIO_TEXT_PIPELINE", "automatic-speech-recognition")
    )
    audio_text_model_id: str = field(
        default_factory=lambda: os.getenv("AUDIO_TEXT_MODEL_ID", "openai/whisper-tiny")
    )
    chat_pipeline: str = field(
        default_factory=lambda: os.getenv("CHAT_PIPELINE", "text-generation")
    )
    chat_model_id: str = field(
        default_factory=lambda: os.getenv("CHAT_MODEL_ID", "TinyLlama/TinyLlama-1.1B-Chat-v1.0")
    )
    model_device: str = field(default_factory=lambda: os.getenv("MODEL_DEVICE", "auto"))
    model_dtype: str = field(default_factory=lambda: os.getenv("MODEL_DTYPE", "auto"))
    preload_models: bool = field(default_factory=lambda: _env_bool("PRELOAD_MODELS", True))
    max_upload_size_mb: int = field(default_factory=lambda: _env_int("MAX_UPLOAD_SIZE_MB", 10))
    chat_max_new_tokens: int = field(default_factory=lambda: _env_int("CHAT_MAX_NEW_TOKENS", 256))

    @property
    def cors_origins(self) -> list[str]:
        origins = [value.strip() for value in self.cors_origins_raw.split(",") if value.strip()]
        return origins or ["http://127.0.0.1:8000"]
