"""Exercises the real ffmpeg conversion path (skipped when ffmpeg is not installed)."""

import shutil
import subprocess
import wave
from pathlib import Path

import pytest
from fastapi import HTTPException

from api.main import _convert_to_wav

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def _make_webm(path: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-loglevel", "error", "-f", "lavfi",
            "-i", "sine=frequency=440:duration=1", "-c:a", "libopus", "-y", str(path),
        ],
        check=True,
    )


def test_webm_is_converted_to_16khz_mono_wav(tmp_path: Path) -> None:
    source = tmp_path / "recording.webm"
    target = tmp_path / "recording.wav"
    _make_webm(source)

    _convert_to_wav(str(source), str(target))

    with wave.open(str(target)) as wav:
        assert wav.getnchannels() == 1
        assert wav.getframerate() == 16000
        assert wav.getnframes() > 0


def test_invalid_audio_returns_400(tmp_path: Path) -> None:
    source = tmp_path / "broken.webm"
    source.write_bytes(b"not really audio")

    with pytest.raises(HTTPException) as excinfo:
        _convert_to_wav(str(source), str(tmp_path / "out.wav"))

    assert excinfo.value.status_code == 400
