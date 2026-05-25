"""Application settings persisted in the database (key-value store)."""
from sqlalchemy import Column, Integer, String, Text, DateTime, func
from app.core.database import Base


class AppSetting(Base):
    """Simple key-value settings table.

    Used for LLM provider config, feature flags, etc.
    Keys are namespaced, e.g. "llm.provider", "llm.config.api_key".
    The `value` column stores JSON-encoded data for complex values.
    """
    __tablename__ = "app_settings"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(255), unique=True, nullable=False, index=True)
    value = Column(Text, nullable=False, default="")
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    updated_by = Column(Integer, nullable=True)  # user_id who last changed it
