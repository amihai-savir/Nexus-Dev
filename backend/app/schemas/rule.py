from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from datetime import datetime
from app.models.rule import EnforcementMode, AlertSeverity, AlertStatus


class GovernanceRuleCreate(BaseModel):
    name: str
    description: Optional[str] = None
    rule_definition: Dict[str, Any]
    enforcement_mode: EnforcementMode = EnforcementMode.SOFT
    project_key: Optional[str] = None


class GovernanceRuleResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    rule_definition: Dict[str, Any]
    enforcement_mode: EnforcementMode
    is_active: bool
    project_key: Optional[str]
    created_by_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class GovernanceRuleUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    rule_definition: Optional[Dict[str, Any]] = None
    enforcement_mode: Optional[EnforcementMode] = None
    is_active: Optional[bool] = None


class GovernanceAlertResponse(BaseModel):
    id: int
    rule_id: int
    severity: AlertSeverity
    status: AlertStatus
    message: str
    entity_type: str
    entity_id: int
    assigned_to_id: Optional[int]
    resolved_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class GovernanceHealthResponse(BaseModel):
    project_key: str
    connectivity_score: float  # 0.0 to 1.0
    total_artifacts: int
    connected_artifacts: int
    orphaned_artifacts: int
    stale_artifacts: int
    open_alerts: int
    governance_violations: int
