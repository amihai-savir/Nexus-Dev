"""Settings API — configure LLM providers and other app settings."""
import json
import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Dict, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.settings import AppSetting
from app.services.llm_providers.registry import (
    list_providers, get_provider, reset_provider, PROVIDER_REGISTRY,
)

logger = logging.getLogger("nexusops.api.settings")
router = APIRouter(prefix="/settings", tags=["Settings"])

# ── DB helpers ────────────────────────────────────────────────────

async def _get_setting(db: AsyncSession, key: str) -> Optional[str]:
    result = await db.execute(select(AppSetting).where(AppSetting.key == key))
    row = result.scalar_one_or_none()
    return row.value if row else None


async def _set_setting(db: AsyncSession, key: str, value: str, user_id: int):
    result = await db.execute(select(AppSetting).where(AppSetting.key == key))
    row = result.scalar_one_or_none()
    if row:
        row.value = value
        row.updated_by = user_id
    else:
        db.add(AppSetting(key=key, value=value, updated_by=user_id))
    await db.commit()


# ── Schemas ───────────────────────────────────────────────────────

class LLMConfigUpdate(BaseModel):
    provider: str  # provider key, e.g. "openai", "anthropic", "ollama", "dell_aia", "mock"
    config: Dict = {}  # provider-specific config fields


class LLMTestRequest(BaseModel):
    provider: str
    config: Dict = {}


# ── Endpoints ─────────────────────────────────────────────────────

@router.get("/llm/providers")
async def get_llm_providers(user: User = Depends(get_current_user)):
    """List all available LLM providers and their config fields."""
    return {"providers": list_providers()}


@router.get("/llm")
async def get_llm_settings(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get current LLM configuration."""
    provider_key = await _get_setting(db, "llm.provider") or "mock"
    config_raw = await _get_setting(db, "llm.config")
    config = json.loads(config_raw) if config_raw else {}

    # Mask sensitive fields for display
    masked_config = {}
    for k, v in config.items():
        if "key" in k.lower() or "secret" in k.lower() or "password" in k.lower() or "token" in k.lower():
            masked_config[k] = "••••••••" if v else ""
        else:
            masked_config[k] = v

    # Get provider metadata
    cls = PROVIDER_REGISTRY.get(provider_key)
    display_name = cls.display_name if cls else provider_key

    return {
        "provider": provider_key,
        "display_name": display_name,
        "config": masked_config,
        "available_providers": list_providers(),
    }


@router.put("/llm")
async def update_llm_settings(
    data: LLMConfigUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Update LLM provider and configuration.

    Accepts provider key + config dict. Sensitive fields (api_key etc.)
    can be sent as "••••••••" to keep the existing value.
    """
    if data.provider not in PROVIDER_REGISTRY:
        raise HTTPException(400, f"Unknown provider: {data.provider}. Available: {list(PROVIDER_REGISTRY.keys())}")

    # Merge with existing config — keep masked fields unchanged
    existing_raw = await _get_setting(db, "llm.config")
    existing = json.loads(existing_raw) if existing_raw else {}

    new_config = {}
    for k, v in data.config.items():
        if v == "••••••••":
            new_config[k] = existing.get(k, "")
        else:
            new_config[k] = v

    await _set_setting(db, "llm.provider", data.provider, user.id)
    await _set_setting(db, "llm.config", json.dumps(new_config), user.id)

    # Reset provider cache so next AI call picks up new config
    reset_provider()

    # Instantiate new provider to verify config
    cls = PROVIDER_REGISTRY[data.provider]
    instance = cls(config=new_config)
    available = instance.is_available()

    logger.info(f"LLM settings updated: provider={data.provider}, available={available} (by user {user.id})")

    return {
        "message": "LLM settings updated",
        "provider": data.provider,
        "display_name": cls.display_name,
        "available": available,
        "model": instance.get_model_name(),
    }


@router.post("/llm/test")
async def test_llm_connection(
    data: LLMTestRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Test an LLM provider connection with the given config.

    Sends a simple test prompt and returns the response or error.
    """
    if data.provider not in PROVIDER_REGISTRY:
        raise HTTPException(400, f"Unknown provider: {data.provider}")

    # Merge masked fields with existing stored config
    existing_raw = await _get_setting(db, "llm.config")
    existing = json.loads(existing_raw) if existing_raw else {}
    config = {}
    for k, v in data.config.items():
        config[k] = existing.get(k, "") if v == "••••••••" else v

    cls = PROVIDER_REGISTRY[data.provider]
    instance = cls(config=config)

    if not instance.is_available():
        return {
            "success": False,
            "error": f"Provider {cls.display_name} is not available. Check your configuration.",
            "model": instance.get_model_name(),
        }

    try:
        response = await instance.chat(
            system="You are a helpful assistant.",
            user="Say 'Hello from NexusOps!' and nothing else.",
        )
        return {
            "success": True,
            "response": response,
            "model": instance.get_model_name(),
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "model": instance.get_model_name(),
        }
