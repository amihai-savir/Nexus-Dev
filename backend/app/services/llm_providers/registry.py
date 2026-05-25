"""LLM provider registry — discovers and instantiates providers."""
import logging
from typing import Dict, Optional, Type
from app.services.llm_providers.base import BaseLLMProvider

logger = logging.getLogger("nexusops.llm.registry")

# Key → class mapping.  Providers self-register at import time.
PROVIDER_REGISTRY: Dict[str, Type[BaseLLMProvider]] = {}

# Cached active provider instance
_active_provider: Optional[BaseLLMProvider] = None
_active_key: Optional[str] = None


def _register_builtin_providers():
    """Import and register all built-in (non-Dell) providers."""
    from app.services.llm_providers.mock_provider import MockProvider
    from app.services.llm_providers.openai_provider import OpenAIProvider
    from app.services.llm_providers.anthropic_provider import AnthropicProvider
    from app.services.llm_providers.ollama_provider import OllamaProvider

    PROVIDER_REGISTRY["mock"] = MockProvider
    PROVIDER_REGISTRY["openai"] = OpenAIProvider
    PROVIDER_REGISTRY["anthropic"] = AnthropicProvider
    PROVIDER_REGISTRY["ollama"] = OllamaProvider

    # Try loading Dell AIA (gitignored in public repo)
    try:
        from app.services.llm_providers.dell_aia import DellAIAProvider
        PROVIDER_REGISTRY["dell_aia"] = DellAIAProvider
        logger.info("Dell AIA provider registered")
    except ImportError:
        logger.info("Dell AIA provider not available (dell_aia.py not present)")
    except Exception as e:
        logger.warning(f"Dell AIA provider failed to load: {e}")


_register_builtin_providers()


def list_providers() -> list:
    """Return metadata about all registered providers (for Settings UI)."""
    result = []
    for key, cls in PROVIDER_REGISTRY.items():
        result.append({
            "key": key,
            "display_name": cls.display_name,
            "config_fields": cls.config_fields,
        })
    return result


def get_provider(provider_key: Optional[str] = None, config: Optional[Dict] = None) -> BaseLLMProvider:
    """Get (or create) a provider instance.

    If provider_key is None, returns the cached active provider (or mock fallback).
    """
    global _active_provider, _active_key  # noqa: PLW0603

    # If requesting the same provider that's already cached, return it
    if provider_key is None and _active_provider is not None:
        return _active_provider
    if provider_key and provider_key == _active_key and _active_provider is not None:
        return _active_provider

    key = provider_key or "mock"
    cls = PROVIDER_REGISTRY.get(key)
    if cls is None:
        logger.warning(f"Unknown provider '{key}' — falling back to mock")
        cls = PROVIDER_REGISTRY["mock"]
        key = "mock"

    instance = cls(config=config) if config else cls()
    _active_provider = instance
    _active_key = key
    logger.info(f"Active LLM provider: {instance.display_name} ({key})")
    return instance


def reset_provider():
    """Force re-creation of the active provider on next call (after settings change)."""
    global _active_provider, _active_key  # noqa: PLW0603
    _active_provider = None
    _active_key = None
