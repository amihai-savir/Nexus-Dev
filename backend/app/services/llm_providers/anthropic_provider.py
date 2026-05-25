"""Anthropic Claude LLM provider."""
import asyncio
import logging
from typing import List, Dict, Optional

from app.services.llm_providers.base import BaseLLMProvider

logger = logging.getLogger("nexusops.llm.anthropic")

LLM_TIMEOUT = 60


class AnthropicProvider(BaseLLMProvider):
    display_name = "Anthropic Claude"
    provider_key = "anthropic"
    config_fields: List[Dict] = [
        {"key": "api_key", "label": "API Key", "type": "password", "required": True},
        {"key": "model", "label": "Model", "type": "text", "required": True,
         "placeholder": "claude-sonnet-4-20250514"},
        {"key": "max_tokens", "label": "Max Tokens", "type": "text", "required": False,
         "placeholder": "4096"},
    ]

    def __init__(self, config: Optional[Dict] = None):
        self._config = config or {}
        self._client = None
        self._available = False
        self._init_client()

    def _init_client(self):
        api_key = self._config.get("api_key", "")
        if not api_key:
            return
        try:
            import anthropic
            self._client = anthropic.Anthropic(api_key=api_key)
            self._available = True
            logger.info(f"Anthropic provider ready — model={self.get_model_name()}")
        except ImportError:
            logger.warning("anthropic package not installed — run: pip install anthropic")
            self._available = False
        except Exception as e:
            logger.error(f"Failed to init Anthropic client: {e}")
            self._available = False

    def is_available(self) -> bool:
        return self._available and self._client is not None

    def get_model_name(self) -> str:
        return self._config.get("model", "claude-sonnet-4-20250514")

    async def chat(self, system: str, user: str) -> str:
        if not self.is_available():
            raise RuntimeError("Anthropic provider not configured")
        model = self.get_model_name()
        max_tokens = int(self._config.get("max_tokens", 4096))

        def _sync():
            resp = self._client.messages.create(
                model=model,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": user}],
            )
            return resp.content[0].text.strip()

        loop = asyncio.get_event_loop()
        return await asyncio.wait_for(
            loop.run_in_executor(None, _sync),
            timeout=LLM_TIMEOUT,
        )
