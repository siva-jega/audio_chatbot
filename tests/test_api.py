from pathlib import Path

from fastapi.testclient import TestClient

import api.main as main_module
from api.config import Config
from api.main import create_app


class FakeModel:
    def transcribe(self, wav_file_path: str) -> str:
        return f"transcribed:{Path(wav_file_path).suffix}"

    def chat(self, query: str) -> str:
        return f"Echo: {query}"


def build_client() -> TestClient:
    app = create_app(Config(preload_models=False), model_service=FakeModel())
    return TestClient(app)


def test_health_endpoint_reports_loaded_model() -> None:
    with build_client() as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"result": True, "models_loaded": True}


def test_chat_returns_clean_reply() -> None:
    with build_client() as client:
        response = client.post("/chat", json={"query": "hello"})

    assert response.status_code == 200
    assert response.json() == {"success": True, "reply": "Echo: hello"}


def test_chat_rejects_empty_query() -> None:
    with build_client() as client:
        response = client.post("/chat", json={"query": ""})

    assert response.status_code == 422


def test_audio_text_rejects_empty_upload() -> None:
    with build_client() as client:
        response = client.post(
            "/audio-text",
            files={"file": ("empty.webm", b"", "audio/webm")},
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "Uploaded file is empty."


def test_audio_text_rejects_unsupported_type() -> None:
    with build_client() as client:
        response = client.post(
            "/audio-text",
            files={"file": ("notes.txt", b"hello", "text/plain")},
        )

    assert response.status_code == 415


def test_audio_text_returns_transcript(monkeypatch) -> None:
    def fake_convert_to_wav(input_path: str, output_path: str) -> None:
        Path(output_path).write_bytes(Path(input_path).read_bytes())

    monkeypatch.setattr(main_module, "_convert_to_wav", fake_convert_to_wav)

    with build_client() as client:
        response = client.post(
            "/audio-text",
            files={"file": ("recording.webm", b"audio-bytes", "audio/webm")},
        )

    assert response.status_code == 200
    assert response.json() == {"success": True, "transcript": "transcribed:.wav"}

def test_root_serves_web_ui() -> None:
    with build_client() as client:
        response = client.get("/")

    assert response.status_code == 200
    assert "<html" in response.text.lower()


def test_audio_text_rejects_oversized_upload() -> None:
    app = create_app(Config(preload_models=False, max_upload_size_mb=1), model_service=FakeModel())
    with TestClient(app) as client:
        response = client.post(
            "/audio-text",
            files={"file": ("big.webm", b"0" * (1024 * 1024 + 1), "audio/webm")},
        )

    assert response.status_code == 413


def test_wav_upload_uses_distinct_files_and_cleans_up(monkeypatch) -> None:
    paths = []

    def convert(source: str, target: str) -> None:
        paths.extend([Path(source), Path(target)])
        assert source != target
        assert Path(source).read_bytes() == b"wav"
        Path(target).write_bytes(b"normalized")

    monkeypatch.setattr(main_module, "_convert_to_wav", convert)
    with build_client() as client:
        response = client.post("/audio-text", files={"file": ("voice.wav", b"wav", "audio/wav")})
    assert response.status_code == 200
    assert len(paths) == 2 and all(not p.exists() for p in paths)
