from pydantic import BaseModel
from typing import Optional, List, Any, Dict
from datetime import datetime
from app.models.work_item import WorkItemType, WorkItemStatus, WorkItemPriority, BoardType


# --- Work Item ---
class WorkItemCreate(BaseModel):
    title: str
    description: Optional[str] = None
    item_type: WorkItemType
    priority: WorkItemPriority = WorkItemPriority.MEDIUM
    story_points: Optional[int] = None
    assignee_id: Optional[int] = None
    parent_id: Optional[int] = None
    sprint_id: Optional[int] = None
    board_id: Optional[int] = None
    project_key: str
    labels: Optional[List[str]] = None
    custom_fields: Optional[Dict[str, Any]] = None


class WorkItemResponse(BaseModel):
    id: int
    key: str
    title: str
    description: Optional[str]
    item_type: WorkItemType
    status: WorkItemStatus
    priority: WorkItemPriority
    story_points: Optional[int]
    assignee_id: Optional[int]
    reporter_id: int
    parent_id: Optional[int]
    sprint_id: Optional[int]
    board_id: Optional[int]
    project_key: str
    connection_score: float
    staleness_status: str
    labels: Optional[List[str]]
    custom_fields: Optional[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime]

    class Config:
        from_attributes = True


class WorkItemUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[WorkItemStatus] = None
    priority: Optional[WorkItemPriority] = None
    story_points: Optional[int] = None
    assignee_id: Optional[int] = None
    parent_id: Optional[int] = None
    sprint_id: Optional[int] = None
    labels: Optional[List[str]] = None
    custom_fields: Optional[Dict[str, Any]] = None


class WorkItemStatusTransition(BaseModel):
    new_status: WorkItemStatus
    comment: Optional[str] = None


# --- Sprint ---
class SprintCreate(BaseModel):
    name: str
    goal: Optional[str] = None
    board_id: int
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None


class SprintResponse(BaseModel):
    id: int
    name: str
    goal: Optional[str]
    board_id: int
    start_date: Optional[datetime]
    end_date: Optional[datetime]
    is_active: bool
    is_completed: bool
    created_at: datetime

    class Config:
        from_attributes = True


# --- Board ---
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
