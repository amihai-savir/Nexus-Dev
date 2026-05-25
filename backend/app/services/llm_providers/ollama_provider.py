"""Ollama (local) LLM provider — uses OpenAI-compatible API."""
import asyncio
import functools
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import List, Dict, Optional

from openai import OpenAI
from app.services.llm_providers.base import BaseLLMProvider

logger = logging.getLogger("nexusops.llm.ollama")

_executor = ThreadPoolExecutor(max_workers=2)
LLM_TIMEOUT = 120  # local models can be slower


class OllamaProvider(BaseLLMProvider):
    display_name = "Ollama (Local)"
    provider_key = "ollama"
    config_fields: List[Dict] = [
        {"key": "base_url", "label": "Ollama URL", "type": "text", "required": True,
         "placeholder": "http://localhost:11434/v1"},
        {"key": "model", "label": "Model", "type": "text", "required": True,
         "placeholder": "llama3"},
    ]

    def __init__(self, config: Optional[Dict] = None):
        self._config = config or {}
        self._client: Optional[OpenAI] = None
        self._available = False
        self._init_client()

    def _init_client(self):
        base_url = self._config.get("base_url", "http://localhost:11434/v1")
        if not base_url:
            return
        try:
            self._client = OpenAI(api_key="ollama", base_url=base_url)
            self._available = True
            logger.info(f"Ollama provider ready — url={base_url} model={self.get_model_name()}")
        except Exception as e:
            logger.error(f"Failed to init Ollama client: {e}")
            self._available = False

    def is_available(self) -> bool:
        return self._available and self._client is not None

    def get_model_name(self) -> str:
        return self._config.get("model", "llama3")

    async def chat(self, system: str, user: str) -> str:
        if not self.is_available():
            raise RuntimeError("Ollama provider not configured")
        model = self.get_model_name()

        def _sync():
            resp = self._client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
            return (resp.choices[0].message.content or "").strip()

        loop = asyncio.get_event_loop()
        return await asyncio.wait_for(
            loop.run_in_executor(_executor, _sync),
            timeout=LLM_TIMEOUT,
        )
