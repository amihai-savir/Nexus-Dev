from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.work_item import (
    WorkItemCreate, WorkItemResponse, WorkItemUpdate, WorkItemStatusTransition,
    SprintCreate, SprintResponse,
    BoardCreate, BoardResponse,
)
from app.services.work_item_service import WorkItemService

router = APIRouter(prefix="/work", tags=["Work Tracking & Agile"])


# --- Work Items ---
@router.post("/items", response_model=WorkItemResponse, status_code=201)
async def create_work_item(
    data: WorkItemCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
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
    return await service.update_work_item(item_id, data)


@router.post("/items/{item_id}/transition")
async def transition_work_item(
    item_id: int,
    transition: WorkItemStatusTransition,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = WorkItemService(db)
    result = await service.transition_status(item_id, transition)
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


# --- Boards ---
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


# --- Sprints ---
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
