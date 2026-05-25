"""Pluggable LLM provider framework.

Providers register themselves via the PROVIDER_REGISTRY dict.
The active provider is selected at runtime from the settings table
(or from environment variables as a fallback).

Architecture:
  base.py          – abstract BaseLLMProvider
  openai_provider  – OpenAI / Azure OpenAI
  anthropic_provider – Anthropic Claude
  ollama_provider  – Local Ollama
  mock_provider    – Offline mock (always available)
  dell_aia.py      – Dell internal AIA  (gitignored for public repo)
"""
from app.services.llm_providers.base import BaseLLMProvider  # noqa: F401
from app.services.llm_providers.registry import get_provider, PROVIDER_REGISTRY  # noqa: F401
