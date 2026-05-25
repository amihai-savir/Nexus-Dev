"""Abstract base class for all LLM providers."""
from abc import ABC, abstractmethod
from typing import List, Dict, Optional


class BaseLLMProvider(ABC):
    """Every LLM provider must implement this interface."""

    # Human-readable name shown in Settings UI
    display_name: str = "Base Provider"
    # Unique key used in config / DB
    provider_key: str = "base"
    # Fields the user must fill in on the Settings page
    # Each entry: {"key": "api_key", "label": "API Key", "type": "password"|"text"|"select", "options": [...]}
    config_fields: List[Dict] = []

    @abstractmethod
    async def chat(self, system: str, user: str) -> str:
        """Send a system+user message and return the assistant's reply (plain text)."""
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if the provider is properly configured and reachable."""
        ...

    def get_model_name(self) -> str:
        """Return the model identifier currently in use."""
        return "unknown"
