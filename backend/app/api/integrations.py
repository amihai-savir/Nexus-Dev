"""Integrations API — manage Confluence, Jira, and GitHub live connections."""
import logging
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.core.database import get_db
from app.core.encryption import encrypt_token
from app.api.deps import get_current_user
from app.models.user import User
from app.models.integration import IntegrationToken, IntegrationType, SyncStatus
from app.schemas.integration import (
    IntegrationTokenCreate, IntegrationTokenResponse, IntegrationStatusResponse,
    ConnectionTestResponse,
    ConfluenceSpaceResponse, ConfluencePageResponse,
    SyncPageRequest, PushPageRequest,
    JiraProjectResponse, JiraIssueResponse,
    SyncIssueRequest, PushWorkItemRequest,
    GitHubRepoIntegrationResponse, MarkdownRecommendationResponse,
    ImportMarkdownRequest, ScanRepoRequest,
    DashboardFeedItem, DashboardFeedResponse,
)
from app.services.confluence_service import ConfluenceService
from app.services.jira_service import JiraService
from app.services.github_integration_service import GitHubIntegrationService

logger = logging.getLogger("nexusops.api.integrations")
router = APIRouter(prefix="/integrations", tags=["Integrations"])


# ══════════════════════════════════════════════════════════════════
#  TOKEN MANAGEMENT
# ══════════════════════════════════════════════════════════════════

@router.get("/status", response_model=IntegrationStatusResponse)
async def get_integration_status(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get the connection status for all integrations."""
    result = await db.execute(
        select(IntegrationToken).where(IntegrationToken.user_id == user.id)
    )
    tokens = result.scalars().all()
    status = {}
    for t in tokens:
        resp = IntegrationTokenResponse(
            id=t.id,
            integration_type=t.integration_type.value if hasattr(t.integration_type, 'value') else t.integration_type,
            base_url=t.base_url,
            username=t.username,
            is_connected=t.is_connected,
            last_sync_at=t.last_sync_at,
            sync_status=t.sync_status.value if hasattr(t.sync_status, 'value') else (t.sync_status or "idle"),
        )
        itype = t.integration_type.value if hasattr(t.integration_type, 'value') else t.integration_type
        status[itype] = resp
    return IntegrationStatusResponse(**status)


@router.post("/tokens", response_model=IntegrationTokenResponse)
async def save_integration_token(
    data: IntegrationTokenCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Save or update an integration token (Confluence, Jira, or GitHub)."""
    valid_types = {e.value for e in IntegrationType}
    if data.integration_type not in valid_types:
        raise HTTPException(400, f"Invalid type. Must be one of: {valid_types}")

    itype = IntegrationType(data.integration_type)

    # Check if token already exists for this user+type
    result = await db.execute(
        select(IntegrationToken).where(
            and_(
                IntegrationToken.user_id == user.id,
                IntegrationToken.integration_type == itype,
            )
        )
    )
    existing = result.scalar_one_or_none()

    encrypted = encrypt_token(data.token)

    if existing:
        existing.encrypted_token = encrypted
        existing.base_url = data.base_url or existing.base_url
        existing.username = data.username or existing.username
        existing.is_connected = False  # will be set on successful test
        existing.sync_status = SyncStatus.IDLE
        token_obj = existing
    else:
        token_obj = IntegrationToken(
            user_id=user.id,
            integration_type=itype,
            encrypted_token=encrypted,
            base_url=data.base_url,
            username=data.username,
        )
        db.add(token_obj)

    await db.flush()
    await db.refresh(token_obj)

    logger.info(f"Integration token saved: type={data.integration_type}, user={user.id}")

    return IntegrationTokenResponse(
        id=token_obj.id,
        integration_type=data.integration_type,
        base_url=token_obj.base_url,
        username=token_obj.username,
        is_connected=token_obj.is_connected,
        last_sync_at=token_obj.last_sync_at,
        sync_status=token_obj.sync_status.value if hasattr(token_obj.sync_status, 'value') else "idle",
    )


@router.delete("/tokens/{integration_type}")
async def delete_integration_token(
    integration_type: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Remove an integration token."""
    valid_types = {e.value for e in IntegrationType}
    if integration_type not in valid_types:
        raise HTTPException(400, f"Invalid type. Must be one of: {valid_types}")

    result = await db.execute(
        select(IntegrationToken).where(
            and_(
                IntegrationToken.user_id == user.id,
                IntegrationToken.integration_type == IntegrationType(integration_type),
            )
        )
    )
    token = result.scalar_one_or_none()
    if not token:
        raise HTTPException(404, "Integration not found")
    await db.delete(token)
    return {"message": f"{integration_type} integration removed"}


# ══════════════════════════════════════════════════════════════════
#  CONNECTION TESTS
# ══════════════════════════════════════════════════════════════════

@router.post("/test/{integration_type}", response_model=ConnectionTestResponse)
async def test_connection(
    integration_type: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Test an integration connection using stored credentials."""
    if integration_type == "confluence":
        svc = ConfluenceService(db, user.id)
        result = await svc.test_connection()
    elif integration_type == "jira":
        svc = JiraService(db, user.id)
        result = await svc.test_connection()
    elif integration_type == "github":
        svc = GitHubIntegrationService(db, user.id)
        result = await svc.test_connection()
    else:
        raise HTTPException(400, "Invalid integration type")

    # Update connection status in DB
    if result.get("success"):
        db_result = await db.execute(
            select(IntegrationToken).where(
                and_(
                    IntegrationToken.user_id == user.id,
                    IntegrationToken.integration_type == IntegrationType(integration_type),
                )
            )
        )
        token = db_result.scalar_one_or_none()
        if token:
            token.is_connected = True
            token.sync_error = None
            await db.flush()

    return ConnectionTestResponse(**result)


# ══════════════════════════════════════════════════════════════════
#  CONFLUENCE ENDPOINTS
# ══════════════════════════════════════════════════════════════════

@router.get("/confluence/spaces", response_model=List[ConfluenceSpaceResponse])
async def list_confluence_spaces(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    svc = ConfluenceService(db, user.id)
    return await svc.list_spaces()


@router.get("/confluence/spaces/{space_key}/pages", response_model=List[ConfluencePageResponse])
async def list_confluence_pages(
    space_key: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    svc = ConfluenceService(db, user.id)
    return await svc.list_pages(space_key)


@router.get("/confluence/pages/{page_id}")
async def get_confluence_page(
    page_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    svc = ConfluenceService(db, user.id)
    return await svc.get_page_content(page_id)


@router.post("/confluence/sync-page")
async def sync_confluence_page(
    data: SyncPageRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Pull a Confluence page into NexusOps wiki."""
    svc = ConfluenceService(db, user.id)
    return await svc.sync_page_to_wiki(data.confluence_page_id)


@router.post("/confluence/push-page")
async def push_page_to_confluence(
    data: PushPageRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Push a NexusOps wiki page back to Confluence."""
    svc = ConfluenceService(db, user.id)
    return await svc.push_page_to_confluence(data.nexusops_page_id)


# ══════════════════════════════════════════════════════════════════
#  JIRA ENDPOINTS
# ══════════════════════════════════════════════════════════════════

@router.get("/jira/projects", response_model=List[JiraProjectResponse])
async def list_jira_projects(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    svc = JiraService(db, user.id)
    return await svc.list_projects()


@router.get("/jira/projects/{project_key}/issues", response_model=List[JiraIssueResponse])
async def list_jira_issues(
    project_key: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    svc = JiraService(db, user.id)
    return await svc.list_issues(project_key)


@router.get("/jira/issues/{issue_key}")
async def get_jira_issue(
    issue_key: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    svc = JiraService(db, user.id)
    return await svc.get_issue_detail(issue_key)


@router.post("/jira/sync-issue")
async def sync_jira_issue(
    data: SyncIssueRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Pull a Jira issue into NexusOps as a work item."""
    svc = JiraService(db, user.id)
    return await svc.sync_issue_to_work_item(data.issue_key, data.project_key)


@router.post("/jira/push-item")
async def push_work_item_to_jira(
    data: PushWorkItemRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Push a NexusOps work item back to Jira."""
    svc = JiraService(db, user.id)
    return await svc.push_work_item_to_jira(data.work_item_id)


# ══════════════════════════════════════════════════════════════════
#  GITHUB ENDPOINTS
# ══════════════════════════════════════════════════════════════════

@router.get("/github/repos", response_model=List[GitHubRepoIntegrationResponse])
async def list_github_repos_integration(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    svc = GitHubIntegrationService(db, user.id)
    return await svc.list_repos()


@router.post("/github/scan-markdown")
async def scan_repo_markdown(
    data: ScanRepoRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Scan a GitHub repo for .md files and store recommendations."""
    svc = GitHubIntegrationService(db, user.id)
    return await svc.scan_repo_for_markdown(data.repo_full_name)


@router.get("/github/markdown-recommendations", response_model=List[MarkdownRecommendationResponse])
async def get_markdown_recommendations(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    svc = GitHubIntegrationService(db, user.id)
    return await svc.get_markdown_recommendations()


@router.post("/github/import-markdown")
async def import_markdown_to_wiki(
    data: ImportMarkdownRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Import a recommended .md file from GitHub into NexusOps wiki."""
    svc = GitHubIntegrationService(db, user.id)
    return await svc.import_markdown_to_wiki(data.recommendation_id)


# ══════════════════════════════════════════════════════════════════
#  UNIFIED DASHBOARD FEED
# ══════════════════════════════════════════════════════════════════

@router.get("/dashboard-feed", response_model=DashboardFeedResponse)
async def get_dashboard_feed(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get a unified activity feed from all connected integrations."""
    items: list = []

    # Check which integrations are connected
    result = await db.execute(
        select(IntegrationToken).where(IntegrationToken.user_id == user.id)
    )
    tokens = {
        (t.integration_type.value if hasattr(t.integration_type, 'value') else t.integration_type): t
        for t in result.scalars().all()
    }

    confluence_connected = "confluence" in tokens and tokens["confluence"].is_connected
    jira_connected = "jira" in tokens and tokens["jira"].is_connected
    github_connected = "github" in tokens and tokens["github"].is_connected

    # Confluence recent updates
    if confluence_connected:
        try:
            svc = ConfluenceService(db, user.id)
            updates = await svc.get_recent_updates(limit=10)
            for u in updates:
                items.append(DashboardFeedItem(
                    source="confluence",
                    type="confluence_page",
                    title=u["title"],
                    subtitle=f'{u.get("space_name", "")} — updated by {u.get("updated_by", "")}',
                    updated=u.get("last_updated", ""),
                ))
        except Exception as e:
            logger.warning(f"Failed to fetch Confluence feed: {e}")

    # Jira recent updates
    if jira_connected:
        try:
            svc = JiraService(db, user.id)
            updates = await svc.get_recent_updates(limit=10)
            for u in updates:
                items.append(DashboardFeedItem(
                    source="jira",
                    type="jira_issue",
                    title=f'[{u["key"]}] {u["summary"]}',
                    subtitle=f'{u.get("project_name", "")} — {u.get("status", "")} — {u.get("assignee", "")}',
                    updated=u.get("updated", ""),
                    extra={"priority": u.get("priority", ""), "issue_type": u.get("issue_type", "")},
                ))
        except Exception as e:
            logger.warning(f"Failed to fetch Jira feed: {e}")

    # GitHub recent activity
    if github_connected:
        try:
            svc = GitHubIntegrationService(db, user.id)
            events = await svc.get_recent_activity(limit=10)
            for ev in events:
                items.append(DashboardFeedItem(
                    source="github",
                    type=ev.get("type", "github_event"),
                    title=f'{ev.get("type", "")} on {ev.get("repo", "")}',
                    subtitle=f'by {ev.get("actor", "")}',
                    updated=ev.get("created_at", ""),
                ))
        except Exception as e:
            logger.warning(f"Failed to fetch GitHub feed: {e}")

    # Sort by updated timestamp (newest first)
    items.sort(key=lambda x: x.updated or "", reverse=True)

    return DashboardFeedResponse(
        items=items,
        confluence_connected=confluence_connected,
        jira_connected=jira_connected,
        github_connected=github_connected,
    )
