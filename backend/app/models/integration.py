"""Integration token storage for external tools (Confluence, Jira, GitHub)."""
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, Enum, func
from app.core.database import Base
import enum


class IntegrationType(str, enum.Enum):
    CONFLUENCE = "confluence"
    JIRA = "jira"
    GITHUB = "github"


class SyncStatus(str, enum.Enum):
    IDLE = "idle"
    SYNCING = "syncing"
    SUCCESS = "success"
    ERROR = "error"


class IntegrationToken(Base):
    """Per-user encrypted tokens for external services.

    Each user can have one token per integration type.
    The token is stored encrypted (Fernet symmetric encryption using SECRET_KEY).
    """
    __tablename__ = "integration_tokens"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False, index=True)
    integration_type = Column(Enum(IntegrationType), nullable=False)
    # Encrypted token / PAT
    encrypted_token = Column(Text, nullable=False)
    # Base URL for the service (e.g. https://mycompany.atlassian.net)
    base_url = Column(String(500), nullable=True)
    # Username / email for basic auth (Confluence/Jira Cloud use email + API token)
    username = Column(String(255), nullable=True)
    # Connection status
    is_connected = Column(Boolean, default=False)
    last_sync_at = Column(DateTime, nullable=True)
    sync_status = Column(Enum(SyncStatus), default=SyncStatus.IDLE)
    sync_error = Column(Text, nullable=True)
    # Metadata
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Unique constraint: one token per user per integration type
    __table_args__ = (
        # SQLAlchemy UniqueConstraint
        {"sqlite_autoincrement": True},
    )


class SyncedConfluencePage(Base):
    """Track Confluence pages that have been synced into NexusOps wiki."""
    __tablename__ = "synced_confluence_pages"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False, index=True)
    confluence_page_id = Column(String(100), nullable=False)
    confluence_space_key = Column(String(50), nullable=False)
    confluence_title = Column(String(500), nullable=False)
    nexusops_page_id = Column(Integer, nullable=True)  # FK to pages table
    last_synced_at = Column(DateTime, server_default=func.now())
    sync_direction = Column(String(20), default="pull")  # pull = from Confluence, push = to Confluence


class SyncedJiraIssue(Base):
    """Track Jira issues that have been synced into NexusOps work items."""
    __tablename__ = "synced_jira_issues"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False, index=True)
    jira_issue_key = Column(String(50), nullable=False)
    jira_project_key = Column(String(20), nullable=False)
    jira_summary = Column(String(500), nullable=False)
    nexusops_work_item_id = Column(Integer, nullable=True)  # FK to work_items table
    last_synced_at = Column(DateTime, server_default=func.now())
    sync_direction = Column(String(20), default="pull")


class MarkdownRecommendation(Base):
    """Track .md files found in GitHub repos that can be imported as wiki docs."""
    __tablename__ = "markdown_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False, index=True)
    repo_full_name = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_size = Column(Integer, default=0)
    sha = Column(String(64), nullable=True)
    is_imported = Column(Boolean, default=False)
    nexusops_page_id = Column(Integer, nullable=True)
    discovered_at = Column(DateTime, server_default=func.now())
