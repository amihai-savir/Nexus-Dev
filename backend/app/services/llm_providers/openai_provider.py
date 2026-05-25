"""OpenAI / Azure OpenAI LLM provider."""
import asyncio
import functools
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import List, Dict, Optional

from openai import OpenAI
from app.services.llm_providers.base import BaseLLMProvider

logger = logging.getLogger("nexusops.llm.openai")

_executor = ThreadPoolExecutor(max_workers=4)
LLM_TIMEOUT = 60


class OpenAIProvider(BaseLLMProvider):
    display_name = "OpenAI"
    provider_key = "openai"
    config_fields: List[Dict] = [
        {"key": "api_key", "label": "API Key", "type": "password", "required": True},
        {"key": "base_url", "label": "Base URL (optional, for Azure / proxies)", "type": "text", "required": False,
         "placeholder": "https://api.openai.com/v1"},
        {"key": "model", "label": "Model", "type": "text", "required": True,
         "placeholder": "gpt-4o-mini"},
        {"key": "temperature", "label": "Temperature", "type": "text", "required": False,
         "placeholder": "0.7"},
    ]

    def __init__(self, config: Optional[Dict] = None):
        self._config = config or {}
        self._client: Optional[OpenAI] = None
        self._available = False
        self._init_client()

    def _init_client(self):
        api_key = self._config.get("api_key", "")
        if not api_key:
            return
        base_url = self._config.get("base_url") or None
        try:
            self._client = OpenAI(api_key=api_key, base_url=base_url)
            self._available = True
            logger.info(f"OpenAI provider ready — model={self.get_model_name()}")
        except Exception as e:
            logger.error(f"Failed to init OpenAI client: {e}")
            self._available = False

    def is_available(self) -> bool:
        return self._available and self._client is not None

    def get_model_name(self) -> str:
        return self._config.get("model", "gpt-4o-mini")

    async def chat(self, system: str, user: str) -> str:
        if not self.is_available():
            raise RuntimeError("OpenAI provider not configured")
        model = self.get_model_name()
        temp = float(self._config.get("temperature", 0.7))

        def _sync():
            resp = self._client.chat.completions.create(
                model=model,
                temperature=temp,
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
