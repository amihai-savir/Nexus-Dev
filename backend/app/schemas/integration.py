"""Pydantic schemas for Integration API."""
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime


# ── Token management ──────────────────────────────────────────────

class IntegrationTokenCreate(BaseModel):
    integration_type: str  # "confluence", "jira", "github"
    token: str  # plain-text token — will be encrypted server-side
    base_url: Optional[str] = None  # e.g. https://mycompany.atlassian.net
    username: Optional[str] = None  # email for Confluence/Jira Cloud


class IntegrationTokenResponse(BaseModel):
    id: int
    integration_type: str
    base_url: Optional[str] = None
    username: Optional[str] = None
    is_connected: bool
    last_sync_at: Optional[datetime] = None
    sync_status: str = "idle"
    has_token: bool = True  # always True if row exists — never expose actual token

    class Config:
        from_attributes = True


class IntegrationStatusResponse(BaseModel):
    confluence: Optional[IntegrationTokenResponse] = None
    jira: Optional[IntegrationTokenResponse] = None
    github: Optional[IntegrationTokenResponse] = None


# ── Connection test ───────────────────────────────────────────────

class ConnectionTestResponse(BaseModel):
    success: bool
    user: Optional[str] = None
    error: Optional[str] = None
    base_url: Optional[str] = None


# ── Confluence ────────────────────────────────────────────────────

class ConfluenceSpaceResponse(BaseModel):
    id: str
    key: str
    name: str
    type: str = "global"
    status: str = "current"


class ConfluencePageResponse(BaseModel):
    id: str
    title: str
    status: str = "current"
    version: int = 1
    last_updated: str = ""
    last_updated_by: str = ""


class SyncPageRequest(BaseModel):
    confluence_page_id: str


class PushPageRequest(BaseModel):
    nexusops_page_id: int


# ── Jira ──────────────────────────────────────────────────────────

class JiraProjectResponse(BaseModel):
    id: str
    key: str
    name: str
    style: str = "classic"
    lead: str = ""


class JiraIssueResponse(BaseModel):
    key: str
    id: str
    summary: str
    status: str = ""
    issue_type: str = ""
    priority: str = ""
    assignee: str = "Unassigned"
    reporter: str = ""
    updated: str = ""
    created: str = ""
    labels: List[str] = []


class SyncIssueRequest(BaseModel):
    issue_key: str
    project_key: str = "NX"


class PushWorkItemRequest(BaseModel):
    work_item_id: int


# ── GitHub ────────────────────────────────────────────────────────

class GitHubRepoIntegrationResponse(BaseModel):
    id: int
    full_name: str
    name: str
    owner: str
    description: str = ""
    html_url: str = ""
    default_branch: str = "main"
    is_private: bool = False
    updated_at: str = ""
    language: str = ""
    stars: int = 0


class MarkdownRecommendationResponse(BaseModel):
    id: int
    repo: str
    path: str
    name: str
    size: int = 0
    discovered_at: str = ""


class ImportMarkdownRequest(BaseModel):
    recommendation_id: int


class ScanRepoRequest(BaseModel):
    repo_full_name: str


# ── Dashboard feed ────────────────────────────────────────────────

class DashboardFeedItem(BaseModel):
    source: str  # "confluence", "jira", "github"
    type: str  # "confluence_page", "jira_issue", "github_event"
    title: str
    subtitle: str = ""
    updated: str = ""
    url: str = ""
    extra: Dict[str, Any] = {}


class DashboardFeedResponse(BaseModel):
    items: List[DashboardFeedItem]
    confluence_connected: bool = False
    jira_connected: bool = False
    github_connected: bool = False
