from pydantic import BaseModel, Field
from typing import Optional, List, Any, Dict
from datetime import datetime
from app.models.work_item import (
    WorkItemType, WorkItemStatus, WorkItemPriority, BoardType,
    LinkType, SeverityLevel, RiskLevel,
)


# ── Work Item ────────────────────────────────────────────────────

class WorkItemCreate(BaseModel):
    title: str
    description: Optional[str] = None
    item_type: WorkItemType
    priority: WorkItemPriority = WorkItemPriority.MEDIUM
    parent_id: Optional[int] = None
    project_key: str

    # Planning
    story_points: Optional[int] = None
    time_estimate_minutes: Optional[int] = None
    assignee_id: Optional[int] = None
    team_id: Optional[int] = None
    sprint_id: Optional[int] = None
    board_id: Optional[int] = None

    # Dates
    start_date: Optional[datetime] = None
    due_date: Optional[datetime] = None

    # Rich fields
    acceptance_criteria: Optional[str] = None
    business_value_statement: Optional[str] = None
    strategic_objective: Optional[str] = None
    problem_statement: Optional[str] = None
    success_metrics: Optional[List[str]] = None
    user_value_statement: Optional[str] = None
    definition_of_done: Optional[List[str]] = None
    severity: Optional[SeverityLevel] = None
    environment: Optional[str] = None
    browser_os: Optional[str] = None

    # Classification
    product_area: Optional[str] = None
    risk_level: Optional[RiskLevel] = None
    labels: Optional[List[str]] = None
    color_label: Optional[str] = None
    target_quarter: Optional[str] = None
    release_version: Optional[str] = None
    fix_version: Optional[str] = None
    budget: Optional[float] = None

    # Extensibility
    custom_fields: Optional[Dict[str, Any]] = None
    checklist: Optional[List[str]] = None


class WorkItemUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[WorkItemStatus] = None
    priority: Optional[WorkItemPriority] = None
    parent_id: Optional[int] = None

    story_points: Optional[int] = None
    time_estimate_minutes: Optional[int] = None
    assignee_id: Optional[int] = None
    team_id: Optional[int] = None
    sprint_id: Optional[int] = None
    board_id: Optional[int] = None

    start_date: Optional[datetime] = None
    due_date: Optional[datetime] = None

    acceptance_criteria: Optional[str] = None
    business_value_statement: Optional[str] = None
    strategic_objective: Optional[str] = None
    problem_statement: Optional[str] = None
    success_metrics: Optional[List[str]] = None
    user_value_statement: Optional[str] = None
    definition_of_done: Optional[List[str]] = None
    severity: Optional[SeverityLevel] = None
    environment: Optional[str] = None
    browser_os: Optional[str] = None
    root_cause: Optional[str] = None

    product_area: Optional[str] = None
    risk_level: Optional[RiskLevel] = None
    labels: Optional[List[str]] = None
    color_label: Optional[str] = None
    target_quarter: Optional[str] = None
    release_version: Optional[str] = None
    fix_version: Optional[str] = None
    budget: Optional[float] = None

    custom_fields: Optional[Dict[str, Any]] = None
    checklist: Optional[List[str]] = None


class WorkItemBrief(BaseModel):
    """Lightweight response for lists and tree nodes."""
    id: int
    key: str
    title: str
    item_type: WorkItemType
    status: WorkItemStatus
    priority: WorkItemPriority
    assignee_id: Optional[int] = None
    parent_id: Optional[int] = None
    story_points: Optional[int] = None
    progress_pct: float = 0.0
    labels: Optional[List[str]] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CommentResponse(BaseModel):
    id: int
    work_item_id: int
    author_id: int
    body: str
    parent_comment_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AttachmentResponse(BaseModel):
    id: int
    work_item_id: int
    file_name: str
    file_url: str
    file_size: Optional[int] = None
    content_type: Optional[str] = None
    uploaded_by: int
    created_at: datetime

    class Config:
        from_attributes = True


class ActivityResponse(BaseModel):
    id: int
    work_item_id: int
    user_id: int
    field_changed: str
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class WorkItemLinkResponse(BaseModel):
    id: int
    source_id: int
    target_id: int
    link_type: LinkType
    created_by: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


class AISuggestionResponse(BaseModel):
    id: int
    work_item_id: int
    suggestion_type: str
    content: str
    accepted: bool
    created_at: datetime

    class Config:
        from_attributes = True


class WorkItemResponse(BaseModel):
    id: int
    key: str
    title: str
    description: Optional[str] = None
    item_type: WorkItemType
    status: WorkItemStatus
    priority: WorkItemPriority

    parent_id: Optional[int] = None
    hierarchy_path: Optional[str] = None

    assignee_id: Optional[int] = None
    reporter_id: int
    team_id: Optional[int] = None

    story_points: Optional[int] = None
    time_estimate_minutes: Optional[int] = None
    time_logged_minutes: int = 0
    sprint_id: Optional[int] = None
    board_id: Optional[int] = None
    project_key: str

    start_date: Optional[datetime] = None
    due_date: Optional[datetime] = None
    resolved_at: Optional[datetime] = None

    acceptance_criteria: Optional[str] = None
    business_value_statement: Optional[str] = None
    strategic_objective: Optional[str] = None
    problem_statement: Optional[str] = None
    success_metrics: Optional[List[str]] = None
    user_value_statement: Optional[str] = None
    definition_of_done: Optional[List[str]] = None
    severity: Optional[SeverityLevel] = None
    environment: Optional[str] = None
    browser_os: Optional[str] = None
    root_cause: Optional[str] = None

    product_area: Optional[str] = None
    risk_level: Optional[RiskLevel] = None
    labels: Optional[List[str]] = None
    color_label: Optional[str] = None
    target_quarter: Optional[str] = None
    release_version: Optional[str] = None
    fix_version: Optional[str] = None
    budget: Optional[float] = None

    progress_pct: float = 0.0
    connection_score: float = 0.0
    staleness_status: str = "fresh"
    ai_summary: Optional[str] = None

    custom_fields: Optional[Dict[str, Any]] = None
    checklist: Optional[List[str]] = None

    created_at: datetime
    updated_at: datetime

    # Inline children counts for tree view
    children_count: int = 0

    class Config:
        from_attributes = True


class WorkItemDetailResponse(WorkItemResponse):
    """Full detail view with nested comments, attachments, activity."""
    comments: List[CommentResponse] = []
    attachments_list: List[AttachmentResponse] = []
    activity_list: List[ActivityResponse] = []
    links: List[WorkItemLinkResponse] = []
    watchers: List[int] = []  # user IDs
    children: List[WorkItemBrief] = []

    class Config:
        from_attributes = True


class WorkItemStatusTransition(BaseModel):
    new_status: WorkItemStatus
    comment: Optional[str] = None


class HierarchyTreeNode(BaseModel):
    """Recursive tree node for hierarchy view."""
    id: int
    key: str
    title: str
    item_type: WorkItemType
    status: WorkItemStatus
    priority: WorkItemPriority
    assignee_id: Optional[int] = None
    story_points: Optional[int] = None
    progress_pct: float = 0.0
    children: List["HierarchyTreeNode"] = []

    class Config:
        from_attributes = True


HierarchyTreeNode.model_rebuild()


# ── Comments ─────────────────────────────────────────────────────

class CommentCreate(BaseModel):
    body: str
    parent_comment_id: Optional[int] = None


class CommentUpdate(BaseModel):
    body: str


# ── Links ────────────────────────────────────────────────────────

class WorkItemLinkCreate(BaseModel):
    target_id: int
    link_type: LinkType


# ── Sprint ───────────────────────────────────────────────────────

class SprintCreate(BaseModel):
    name: str
    goal: Optional[str] = None
    board_id: int
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None


class SprintResponse(BaseModel):
    id: int
    name: str
    goal: Optional[str] = None
    board_id: int
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    is_active: bool
    is_completed: bool
    velocity: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ── Board ────────────────────────────────────────────────────────

class BoardCreate(BaseModel):
    name: str
    board_type: BoardType = BoardType.SCRUM
    project_key: str
    columns: Optional[List[str]] = None


class BoardResponse(BaseModel):
    id: int
    name: str
    board_type: BoardType
    project_key: str
    columns: List[str]
    owner_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ── Team ─────────────────────────────────────────────────────────

class TeamCreate(BaseModel):
    name: str
    description: Optional[str] = None
    project_key: Optional[str] = None
    lead_id: Optional[int] = None


class TeamResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    project_key: Optional[str] = None
    lead_id: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


class TeamMemberAdd(BaseModel):
    user_id: int
    role: str = "member"
