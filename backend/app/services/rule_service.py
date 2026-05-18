from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from fastapi import HTTPException
from typing import List, Optional
from datetime import datetime, timezone, timedelta
from app.models.rule import GovernanceRule, GovernanceAlert, EnforcementMode, AlertSeverity, AlertStatus
from app.models.link import EntityLink, EntityType
from app.models.work_item import WorkItem
from app.models.document import Page
from app.models.github import GitHubPR
from app.schemas.rule import (
    GovernanceRuleCreate, GovernanceRuleUpdate, GovernanceHealthResponse,
)
from app.core.config import settings


class RuleService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # --- Rules CRUD ---
    async def create_rule(self, data: GovernanceRuleCreate, created_by_id: int) -> GovernanceRule:
        rule = GovernanceRule(
            name=data.name,
            description=data.description,
            rule_definition=data.rule_definition,
            enforcement_mode=data.enforcement_mode,
            project_key=data.project_key,
            created_by_id=created_by_id,
        )
        self.db.add(rule)
        await self.db.flush()
        await self.db.refresh(rule)
        return rule

    async def get_rules(self, project_key: Optional[str] = None) -> List[GovernanceRule]:
        query = select(GovernanceRule).where(GovernanceRule.is_active == True)
        if project_key:
            query = query.where(
                (GovernanceRule.project_key == project_key) | (GovernanceRule.project_key == None)
            )
        result = await self.db.execute(query.order_by(GovernanceRule.name))
        return list(result.scalars().all())

    async def update_rule(self, rule_id: int, data: GovernanceRuleUpdate) -> GovernanceRule:
        result = await self.db.execute(select(GovernanceRule).where(GovernanceRule.id == rule_id))
        rule = result.scalar_one_or_none()
        if not rule:
            raise HTTPException(status_code=404, detail="Rule not found")
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(rule, field, value)
        await self.db.flush()
        await self.db.refresh(rule)
        return rule

    # --- Alerts ---
    async def get_alerts(
        self,
        status_filter: Optional[AlertStatus] = None,
        limit: int = 50,
    ) -> List[GovernanceAlert]:
        query = select(GovernanceAlert)
        if status_filter:
            query = query.where(GovernanceAlert.status == status_filter)
        result = await self.db.execute(
            query.order_by(GovernanceAlert.created_at.desc()).limit(limit)
        )
        return list(result.scalars().all())

    async def resolve_alert(self, alert_id: int) -> GovernanceAlert:
        result = await self.db.execute(
            select(GovernanceAlert).where(GovernanceAlert.id == alert_id)
        )
        alert = result.scalar_one_or_none()
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found")
        alert.status = AlertStatus.RESOLVED
        alert.resolved_at = datetime.now(timezone.utc)
        await self.db.flush()
        await self.db.refresh(alert)
        return alert

    # --- Governance Health ---
    async def compute_project_health(self, project_key: str) -> GovernanceHealthResponse:
        """Compute connectivity health score for a project."""
        # Count total work items
        result = await self.db.execute(
            select(func.count(WorkItem.id)).where(WorkItem.project_key == project_key)
        )
        total_items = result.scalar() or 0

        # Count work items with at least one link
        linked_subq = (
            select(EntityLink.source_entity_id)
            .where(EntityLink.source_entity_type.in_([
                EntityType.STORY, EntityType.BUG, EntityType.FEATURE,
                EntityType.EPIC, EntityType.INITIATIVE,
            ]))
            .distinct()
        )
        result = await self.db.execute(
            select(func.count(WorkItem.id)).where(
                and_(
                    WorkItem.project_key == project_key,
                    WorkItem.id.in_(linked_subq),
                )
            )
        )
        connected_items = result.scalar() or 0
        orphaned = total_items - connected_items

        # Count stale items
        stale_threshold = datetime.now(timezone.utc) - timedelta(
            days=settings.DOC_STALE_THRESHOLD_DAYS
        )
        result = await self.db.execute(
            select(func.count(WorkItem.id)).where(
                and_(
                    WorkItem.project_key == project_key,
                    WorkItem.updated_at < stale_threshold,
                )
            )
        )
        stale_items = result.scalar() or 0

        # Count open alerts
        result = await self.db.execute(
            select(func.count(GovernanceAlert.id)).where(
                GovernanceAlert.status == AlertStatus.OPEN
            )
        )
        open_alerts = result.scalar() or 0

        connectivity_score = connected_items / total_items if total_items > 0 else 0.0

        return GovernanceHealthResponse(
            project_key=project_key,
            connectivity_score=round(connectivity_score, 2),
            total_artifacts=total_items,
            connected_artifacts=connected_items,
            orphaned_artifacts=orphaned,
            stale_artifacts=stale_items,
            open_alerts=open_alerts,
            governance_violations=0,  # TODO: count actual violations
        )

    # --- Staleness Detection ---
    async def run_staleness_check(self) -> List[GovernanceAlert]:
        """Run staleness detection across all documents and work items."""
        alerts = []

        # Check stale documents
        stale_threshold = datetime.now(timezone.utc) - timedelta(
            days=settings.DOC_STALE_THRESHOLD_DAYS
        )
        result = await self.db.execute(
            select(Page).where(Page.updated_at < stale_threshold)
        )
        stale_pages = result.scalars().all()

        for page in stale_pages:
            # Check if there's already an open alert for this page
            existing = await self.db.execute(
                select(GovernanceAlert).where(
                    and_(
                        GovernanceAlert.entity_type == "page",
                        GovernanceAlert.entity_id == page.id,
                        GovernanceAlert.status == AlertStatus.OPEN,
                    )
                )
            )
            if existing.scalar_one_or_none():
                continue

            alert = GovernanceAlert(
                rule_id=0,  # System rule
                severity=AlertSeverity.WARNING,
                message=f"Page '{page.title}' has not been updated in {settings.DOC_STALE_THRESHOLD_DAYS}+ days",
                entity_type="page",
                entity_id=page.id,
                assigned_to_id=page.author_id,
            )
            self.db.add(alert)
            alerts.append(alert)

        # Check unlinked PRs
        result = await self.db.execute(
            select(GitHubPR).where(
                and_(
                    GitHubPR.is_linked == False,
                    GitHubPR.status == "open",
                )
            )
        )
        unlinked_prs = result.scalars().all()

        for pr in unlinked_prs:
            existing = await self.db.execute(
                select(GovernanceAlert).where(
                    and_(
                        GovernanceAlert.entity_type == "pr",
                        GovernanceAlert.entity_id == pr.id,
                        GovernanceAlert.status == AlertStatus.OPEN,
                    )
                )
            )
            if existing.scalar_one_or_none():
                continue

            alert = GovernanceAlert(
                rule_id=0,
                severity=AlertSeverity.ERROR,
                message=f"PR #{pr.number} '{pr.title}' has no linked Story/Bug. Link required before merge.",
                entity_type="pr",
                entity_id=pr.id,
            )
            self.db.add(alert)
            alerts.append(alert)

        await self.db.flush()
        return alerts
