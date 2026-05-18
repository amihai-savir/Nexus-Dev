from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.rule import AlertStatus
from app.schemas.rule import (
    GovernanceRuleCreate, GovernanceRuleResponse, GovernanceRuleUpdate,
    GovernanceAlertResponse, GovernanceHealthResponse,
)
from app.services.rule_service import RuleService

router = APIRouter(prefix="/governance", tags=["Governance & Compliance"])


# --- Rules ---
@router.post("/rules", response_model=GovernanceRuleResponse, status_code=201)
async def create_rule(
    data: GovernanceRuleCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = RuleService(db)
    return await service.create_rule(data, user.id)


@router.get("/rules", response_model=List[GovernanceRuleResponse])
async def list_rules(
    project_key: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = RuleService(db)
    return await service.get_rules(project_key)


@router.put("/rules/{rule_id}", response_model=GovernanceRuleResponse)
async def update_rule(
    rule_id: int,
    data: GovernanceRuleUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = RuleService(db)
    return await service.update_rule(rule_id, data)


# --- Alerts ---
@router.get("/alerts", response_model=List[GovernanceAlertResponse])
async def list_alerts(
    status: Optional[AlertStatus] = Query(None),
    limit: int = Query(50, le=200),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = RuleService(db)
    return await service.get_alerts(status, limit)


@router.post("/alerts/{alert_id}/resolve", response_model=GovernanceAlertResponse)
async def resolve_alert(
    alert_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = RuleService(db)
    return await service.resolve_alert(alert_id)


# --- Health ---
@router.get("/health/{project_key}", response_model=GovernanceHealthResponse)
async def get_project_health(
    project_key: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = RuleService(db)
    return await service.compute_project_health(project_key)


# --- Staleness Check ---
@router.post("/staleness-check")
async def run_staleness_check(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = RuleService(db)
    alerts = await service.run_staleness_check()
    return {
        "alerts_created": len(alerts),
        "message": f"Staleness check completed. {len(alerts)} new alerts created.",
    }
