from typing import Any

import torch
from transformers import pipeline

from api.config import Config


class Model:
    def __init__(self, config: Config | None = None):
        self.config = config or Config()
        device = self._resolve_device()
        dtype = self._resolve_dtype(device)
        pipeline_kwargs = {
            "torch_dtype": dtype,
            "device": device,
        }
        self.transcriber = pipeline(
            self.config.audio_text_pipeline,
            model=self.config.audio_text_model_id,
            **pipeline_kwargs,
        )
        self.chatter = pipeline(
            self.config.chat_pipeline,
            model=self.config.chat_model_id,
            **pipeline_kwargs,
        )

    def _resolve_device(self) -> int:
        requested_device = self.config.model_device.strip().lower()
        if requested_device == "cpu":
            return -1
        if requested_device in {"cuda", "gpu"} and torch.cuda.is_available():
            return 0
        return 0 if torch.cuda.is_available() else -1

    def _resolve_dtype(self, device: int) -> torch.dtype:
        requested_dtype = self.config.model_dtype.strip().lower()
        supported_dtypes = {
            "float32": torch.float32,
            "float16": torch.float16,
            "bfloat16": torch.bfloat16,
        }
        if requested_dtype == "auto":
            return torch.float16 if device >= 0 else torch.float32
        dtype = supported_dtypes.get(requested_dtype, torch.float32)
        if device < 0 and dtype in {torch.float16, torch.bfloat16}:
            return torch.float32
        return dtype

    def transcribe(self, wav_file_path: str) -> str:
        response = self.transcriber(wav_file_path)
        if isinstance(response, dict):
            return str(response.get("text", "")).strip()
        return str(response).strip()

    def chat(self, query: str) -> str:
        messages = [{"role": "user", "content": query.strip()}]
        response = self.chatter(
            messages,
            max_new_tokens=self.config.chat_max_new_tokens,
            return_full_text=False,
        )
        return self._extract_reply(response)

    def _extract_reply(self, response: Any) -> str:
        if not response:
            return ""
        first_item = response[0] if isinstance(response, list) else response
        generated_text = first_item.get("generated_text") if isinstance(first_item, dict) else first_item
        if isinstance(generated_text, str):
            return generated_text.strip()
        if isinstance(generated_text, list):
            for message in reversed(generated_text):
                if isinstance(message, dict) and message.get("role") == "assistant" and message.get("content"):
                    return str(message["content"]).strip()
            for message in reversed(generated_text):
                if isinstance(message, dict) and message.get("content"):
                    return str(message["content"]).strip()
        return str(generated_text).strip()