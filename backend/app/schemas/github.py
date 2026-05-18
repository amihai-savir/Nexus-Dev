from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from app.models.github import PRStatus


class GitHubRepoCreate(BaseModel):
    github_id: int
    full_name: str
    name: str
    owner: str
    default_branch: str = "main"
    html_url: str
    description: Optional[str] = None
    is_private: bool = False


class GitHubRepoResponse(BaseModel):
    id: int
    github_id: int
    full_name: str
    name: str
    owner: str
    default_branch: str
    html_url: str
    description: Optional[str]
    is_private: bool
    connected_by_user_id: int
    created_at: datetime
    synced_at: Optional[datetime]

    class Config:
        from_attributes = True


class GitHubPRResponse(BaseModel):
    id: int
    github_id: int
    number: int
    repo_id: int
    title: str
    body: Optional[str]
    status: PRStatus
    author: str
    head_branch: str
    base_branch: str
    html_url: str
    is_linked: bool
    ci_status: Optional[str]
    labels: Optional[List[str]]
    merged_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class GitHubCommitResponse(BaseModel):
    id: int
    sha: str
    repo_id: int
    message: str
    author: str
    author_email: Optional[str]
    html_url: str
    committed_at: datetime
    created_at: datetime

    class Config:
        from_attributes = True


class GitHubWebhookPayload(BaseModel):
    """Generic webhook payload — actual structure varies by event type."""
    action: Optional[str] = None
    sender: Optional[dict] = None
    repository: Optional[dict] = None
    pull_request: Optional[dict] = None
    commits: Optional[list] = None
    ref: Optional[str] = None


class UnlinkedPRResponse(BaseModel):
    pr_id: int
    pr_number: int
    title: str
    html_url: str
    repo_full_name: str
    author: str
    created_at: datetime
