from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.work_item import (
    WorkItemCreate, WorkItemResponse, WorkItemUpdate, WorkItemStatusTransition,
    WorkItemDetailResponse, WorkItemBrief,
    CommentCreate, CommentUpdate, CommentResponse,
    AttachmentResponse, ActivityResponse,
    WorkItemLinkCreate, WorkItemLinkResponse,
    SprintCreate, SprintResponse,
    BoardCreate, BoardResponse,
    TeamCreate, TeamResponse, TeamMemberAdd,
)
from app.services.work_item_service import WorkItemService

router = APIRouter(prefix="/work", tags=["Work Tracking & Agile"])


# ── Work Items CRUD ──────────────────────────────────────────────

@router.post("/items", response_model=WorkItemResponse, status_code=201)
async def create_work_item(
    data: WorkItemCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Create a work item. Hierarchy enforcement: non-Theme items MUST have a valid parent."""
    service = WorkItemService(db)
    return await service.create_work_item(data, user.id)


@router.get("/items", response_model=List[WorkItemResponse])
async def list_work_items(
    project_key: Optional[str] = Query(None),
    item_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    assignee_id: Optional[int] = Query(None),
    sprint_id: Optional[int] = Query(None),
    parent_id: Optional[int] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.get_work_items(
        project_key=project_key,
        item_type=item_type,
        status_filter=status,
        assignee_id=assignee_id,
        sprint_id=sprint_id,
        parent_id=parent_id,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get("/items/{item_id}", response_model=WorkItemResponse)
async def get_work_item(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.get_work_item(item_id)


@router.get("/items/{item_id}/detail", response_model=WorkItemDetailResponse)
async def get_work_item_detail(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Full detail: item + comments + attachments + activity + links + watchers + children."""
    service = WorkItemService(db)
    return await service.get_work_item_detail(item_id, user.id)


@router.get("/items/key/{key}", response_model=WorkItemResponse)
async def get_work_item_by_key(
    key: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.get_work_item_by_key(key)


@router.put("/items/{item_id}", response_model=WorkItemResponse)
async def update_work_item(
    item_id: int,
    data: WorkItemUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.update_work_item(item_id, data, user.id)


@router.post("/items/{item_id}/transition")
async def transition_work_item(
    item_id: int,
    transition: WorkItemStatusTransition,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    result = await service.transition_status(item_id, transition, user.id)
    if result["blocked"]:
        return {
            "success": False,
            "blocked": True,
            "violations": result["violations"],
            "message": "Transition blocked by governance rules",
        }
    return {
        "success": True,
        "old_status": result["old_status"].value if hasattr(result["old_status"], 'value') else result["old_status"],
        "new_status": result["new_status"].value if hasattr(result["new_status"], 'value') else result["new_status"],
    }


@router.delete("/items/{item_id}", status_code=204)
async def delete_work_item(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    await service.delete_work_item(item_id)


# ── Hierarchy Tree ───────────────────────────────────────────────

@router.get("/hierarchy/{project_key}")
async def get_hierarchy_tree(
    project_key: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Full collapsible hierarchy tree: Theme → Initiative → Epic → Feature → Story/Bug → Task."""
    service = WorkItemService(db)
    return await service.get_hierarchy_tree(project_key)


# ── Comments ─────────────────────────────────────────────────────

@router.post("/items/{item_id}/comments", response_model=CommentResponse, status_code=201)
async def add_comment(
    item_id: int,
    data: CommentCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.add_comment(item_id, data, user.id)


@router.get("/items/{item_id}/comments", response_model=List[CommentResponse])
async def list_comments(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.get_comments(item_id)


@router.put("/comments/{comment_id}", response_model=CommentResponse)
async def update_comment(
    comment_id: int,
    data: CommentUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.update_comment(comment_id, data, user.id)


@router.delete("/comments/{comment_id}", status_code=204)
async def delete_comment(
    comment_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    await service.delete_comment(comment_id, user.id)


# ── Watchers ─────────────────────────────────────────────────────

@router.post("/items/{item_id}/watch", status_code=204)
async def watch_item(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    await service.add_watcher(item_id, user.id)


@router.delete("/items/{item_id}/watch", status_code=204)
async def unwatch_item(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    await service.remove_watcher(item_id, user.id)


@router.get("/items/{item_id}/watchers")
async def list_watchers(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return {"watchers": await service.get_watchers(item_id)}


# ── Links (Dependencies) ────────────────────────────────────────

@router.post("/items/{item_id}/links", response_model=WorkItemLinkResponse, status_code=201)
async def add_link(
    item_id: int,
    data: WorkItemLinkCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.add_link(item_id, data, user.id)


@router.get("/items/{item_id}/links", response_model=List[WorkItemLinkResponse])
async def list_links(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.get_links(item_id)


@router.delete("/links/{link_id}", status_code=204)
async def delete_link(
    link_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    await service.delete_link(link_id)


# ── Activity Log ─────────────────────────────────────────────────

@router.get("/items/{item_id}/activity", response_model=List[ActivityResponse])
async def list_activity(
    item_id: int,
    limit: int = Query(50, le=200),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.get_activity(item_id, limit)


# ── Boards ───────────────────────────────────────────────────────

@router.post("/boards", response_model=BoardResponse, status_code=201)
async def create_board(
    data: BoardCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.create_board(data, user.id)


@router.get("/boards", response_model=List[BoardResponse])
async def list_boards(
    project_key: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.get_boards(project_key)


@router.get("/boards/{board_id}", response_model=BoardResponse)
async def get_board(
    board_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.get_board(board_id)


# ── Sprints ──────────────────────────────────────────────────────

@router.post("/sprints", response_model=SprintResponse, status_code=201)
async def create_sprint(
    data: SprintCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.create_sprint(data)


@router.get("/boards/{board_id}/sprints", response_model=List[SprintResponse])
async def list_sprints(
    board_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.get_sprints(board_id)


@router.post("/sprints/{sprint_id}/start", response_model=SprintResponse)
async def start_sprint(
    sprint_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.start_sprint(sprint_id)


@router.post("/sprints/{sprint_id}/complete", response_model=SprintResponse)
async def complete_sprint(
    sprint_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.complete_sprint(sprint_id)


# ── Teams ────────────────────────────────────────────────────────

@router.post("/teams", response_model=TeamResponse, status_code=201)
async def create_team(
    data: TeamCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.create_team(data)


@router.get("/teams", response_model=List[TeamResponse])
async def list_teams(
    project_key: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.get_teams(project_key)


@router.post("/teams/{team_id}/members", status_code=201)
async def add_team_member(
    team_id: int,
    data: TeamMemberAdd,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    return await service.add_team_member(team_id, data)


@router.delete("/teams/{team_id}/members/{user_id}", status_code=204)
async def remove_team_member(
    team_id: int,
    user_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    await service.remove_team_member(team_id, user_id)
