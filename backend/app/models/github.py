import enum
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Boolean, Enum as SAEnum, JSON
from app.core.database import Base


class PRStatus(str, enum.Enum):
    OPEN = "open"
    CLOSED = "closed"
    MERGED = "merged"


class GitHubRepo(Base):
    __tablename__ = "github_repos"

    id = Column(Integer, primary_key=True, index=True)
    github_id = Column(Integer, unique=True, index=True, nullable=False)
    full_name = Column(String(500), nullable=False)  # e.g., "org/repo"
    name = Column(String(255), nullable=False)
    owner = Column(String(255), nullable=False)
    default_branch = Column(String(255), default="main")
    html_url = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    is_private = Column(Boolean, default=False)
    webhook_id = Column(Integer, nullable=True)
    connected_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    synced_at = Column(DateTime(timezone=True), nullable=True)


class GitHubPR(Base):
    __tablename__ = "github_prs"

    id = Column(Integer, primary_key=True, index=True)
    github_id = Column(Integer, index=True, nullable=False)
    number = Column(Integer, nullable=False)
    repo_id = Column(Integer, ForeignKey("github_repos.id"), nullable=False)
    title = Column(String(500), nullable=False)
    body = Column(Text, nullable=True)
    status = Column(SAEnum(PRStatus), default=PRStatus.OPEN)
    author = Column(String(255), nullable=False)
    head_branch = Column(String(255), nullable=False)
    base_branch = Column(String(255), nullable=False)
    html_url = Column(String(500), nullable=False)
    is_linked = Column(Boolean, default=False)  # Has a linked Story/Bug
    ci_status = Column(String(50), nullable=True)  # success, failure, pending
    labels = Column(JSON, nullable=True)
    merged_at = Column(DateTime(timezone=True), nullable=True)
    closed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class GitHubCommit(Base):
    __tablename__ = "github_commits"

    id = Column(Integer, primary_key=True, index=True)
    sha = Column(String(40), unique=True, index=True, nullable=False)
    repo_id = Column(Integer, ForeignKey("github_repos.id"), nullable=False)
    message = Column(Text, nullable=False)
    author = Column(String(255), nullable=False)
    author_email = Column(String(255), nullable=True)
    html_url = Column(String(500), nullable=False)
    committed_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class GitHubBranch(Base):
    __tablename__ = "github_branches"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    repo_id = Column(Integer, ForeignKey("github_repos.id"), nullable=False)
    sha = Column(String(40), nullable=False)
    is_protected = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
