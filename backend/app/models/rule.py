import enum
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Boolean, Enum as SAEnum, JSON
from app.core.database import Base


class EnforcementMode(str, enum.Enum):
    HARD = "hard"  # Block transitions
    SOFT = "soft"  # Warn only


class AlertSeverity(str, enum.Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class AlertStatus(str, enum.Enum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class GovernanceRule(Base):
    __tablename__ = "governance_rules"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    rule_definition = Column(JSON, nullable=False)  # Structured rule config
    enforcement_mode = Column(SAEnum(EnforcementMode), default=EnforcementMode.SOFT)
    is_active = Column(Boolean, default=True)
    project_key = Column(String(20), nullable=True)  # Null = global rule
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class GovernanceAlert(Base):
    __tablename__ = "governance_alerts"

    id = Column(Integer, primary_key=True, index=True)
    rule_id = Column(Integer, ForeignKey("governance_rules.id"), nullable=False)
    severity = Column(SAEnum(AlertSeverity), default=AlertSeverity.WARNING)
    status = Column(SAEnum(AlertStatus), default=AlertStatus.OPEN)
    message = Column(Text, nullable=False)
    entity_type = Column(String(50), nullable=False)
    entity_id = Column(Integer, nullable=False)
    assigned_to_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
