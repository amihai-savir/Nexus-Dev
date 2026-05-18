from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from fastapi import HTTPException, status
from typing import List, Optional
from datetime import datetime, timezone
from app.models.work_item import WorkItem, Sprint, Board, WorkItemStatus
from app.models.link import EntityLink, EntityType, LinkType
from app.schemas.work_item import (
    WorkItemCreate, WorkItemUpdate, WorkItemStatusTransition,
    SprintCreate, BoardCreate,
)


class WorkItemService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # --- Key Generation ---
    async def _generate_key(self, project_key: str) -> str:
        result = await self.db.execute(
            select(func.count(WorkItem.id)).where(WorkItem.project_key == project_key)
        )
        count = result.scalar() or 0
        return f"{project_key}-{count + 1}"

    # --- Work Items ---
    async def create_work_item(self, data: WorkItemCreate, reporter_id: int) -> WorkItem:
        key = await self._generate_key(data.project_key)
        item = WorkItem(
            key=key,
            title=data.title,
            description=data.description,
            item_type=data.item_type,
            priority=data.priority,
            story_points=data.story_points,
            assignee_id=data.assignee_id,
            reporter_id=reporter_id,
            parent_id=data.parent_id,
            sprint_id=data.sprint_id,
            board_id=data.board_id,
            project_key=data.project_key,
            labels=data.labels,
            custom_fields=data.custom_fields,
        )
        self.db.add(item)
        await self.db.flush()
        await self.db.refresh(item)
        return item

    async def get_work_items(
        self,
        project_key: Optional[str] = None,
        item_type: Optional[str] = None,
        status_filter: Optional[str] = None,
        assignee_id: Optional[int] = None,
        sprint_id: Optional[int] = None,
        parent_id: Optional[int] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[WorkItem]:
        query = select(WorkItem)
        if project_key:
            query = query.where(WorkItem.project_key == project_key)
        if item_type:
            query = query.where(WorkItem.item_type == item_type)
        if status_filter:
            query = query.where(WorkItem.status == status_filter)
        if assignee_id:
            query = query.where(WorkItem.assignee_id == assignee_id)
        if sprint_id:
            query = query.where(WorkItem.sprint_id == sprint_id)
        if parent_id:
            query = query.where(WorkItem.parent_id == parent_id)
        query = query.order_by(WorkItem.created_at.desc()).limit(limit).offset(offset)
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get_work_item(self, item_id: int) -> WorkItem:
        result = await self.db.execute(select(WorkItem).where(WorkItem.id == item_id))
        item = result.scalar_one_or_none()
        if not item:
            raise HTTPException(status_code=404, detail="Work item not found")
        return item

    async def get_work_item_by_key(self, key: str) -> WorkItem:
        result = await self.db.execute(select(WorkItem).where(WorkItem.key == key))
        item = result.scalar_one_or_none()
        if not item:
            raise HTTPException(status_code=404, detail="Work item not found")
        return item

    async def update_work_item(self, item_id: int, data: WorkItemUpdate) -> WorkItem:
        item = await self.get_work_item(item_id)
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(item, field, value)
        await self.db.flush()
        await self.db.refresh(item)
        return item

    async def transition_status(
        self, item_id: int, transition: WorkItemStatusTransition
    ) -> dict:
        """Transition work item status with governance rule checking."""
        item = await self.get_work_item(item_id)
        old_status = item.status

        # Check governance rules for "Done" transition
        violations = []
        if transition.new_status == WorkItemStatus.DONE:
            violations = await self._check_completion_rules(item)

        if violations:
            return {
                "success": False,
                "blocked": True,
                "violations": violations,
                "item": item,
            }

        item.status = transition.new_status
        if transition.new_status == WorkItemStatus.DONE:
            item.resolved_at = datetime.now(timezone.utc)

        await self.db.flush()
        await self.db.refresh(item)
        return {
            "success": True,
            "blocked": False,
            "old_status": old_status,
            "new_status": item.status,
            "item": item,
        }

    async def _check_completion_rules(self, item: WorkItem) -> List[str]:
        """Check if a work item meets all governance rules for completion."""
        violations = []

        # Check: Story/Bug must have a linked PR
        if item.item_type in ("story", "bug"):
            result = await self.db.execute(
                select(EntityLink).where(
                    and_(
                        EntityLink.source_entity_type == EntityType.STORY
                        if item.item_type == "story"
                        else EntityLink.source_entity_type == EntityType.BUG,
                        EntityLink.source_entity_id == item.id,
                        EntityLink.target_entity_type == EntityType.PR,
                    )
                )
            )
            if not result.scalar_one_or_none():
                violations.append(f"{item.key}: No linked PR found. A merged PR is required to close this item.")

            # Check: Must have linked design doc
            result = await self.db.execute(
                select(EntityLink).where(
                    and_(
                        EntityLink.source_entity_id == item.id,
                        EntityLink.target_entity_type == EntityType.DESIGN_DOC,
                    )
                )
            )
            if not result.scalar_one_or_none():
                violations.append(f"{item.key}: No linked design document found.")

        return violations

    async def delete_work_item(self, item_id: int) -> None:
        item = await self.get_work_item(item_id)
        await self.db.delete(item)

    # --- Boards ---
    async def create_board(self, data: BoardCreate, owner_id: int) -> Board:
        board = Board(
            name=data.name,
            board_type=data.board_type,
            project_key=data.project_key,
            columns=data.columns or ["Backlog", "To Do", "In Progress", "In Review", "Done"],
            owner_id=owner_id,
        )
        self.db.add(board)
        await self.db.flush()
        await self.db.refresh(board)
        return board

    async def get_boards(self, project_key: Optional[str] = None) -> List[Board]:
        query = select(Board)
        if project_key:
            query = query.where(Board.project_key == project_key)
        result = await self.db.execute(query.order_by(Board.name))
        return list(result.scalars().all())

    async def get_board(self, board_id: int) -> Board:
        result = await self.db.execute(select(Board).where(Board.id == board_id))
        board = result.scalar_one_or_none()
        if not board:
            raise HTTPException(status_code=404, detail="Board not found")
        return board

    # --- Sprints ---
    async def create_sprint(self, data: SprintCreate) -> Sprint:
        sprint = Sprint(
            name=data.name,
            goal=data.goal,
            board_id=data.board_id,
            start_date=data.start_date,
            end_date=data.end_date,
        )
        self.db.add(sprint)
        await self.db.flush()
        await self.db.refresh(sprint)
        return sprint

    async def get_sprints(self, board_id: int) -> List[Sprint]:
        result = await self.db.execute(
            select(Sprint).where(Sprint.board_id == board_id).order_by(Sprint.created_at.desc())
        )
        return list(result.scalars().all())

    async def start_sprint(self, sprint_id: int) -> Sprint:
        result = await self.db.execute(select(Sprint).where(Sprint.id == sprint_id))
        sprint = result.scalar_one_or_none()
        if not sprint:
            raise HTTPException(status_code=404, detail="Sprint not found")
        sprint.is_active = True
        sprint.start_date = sprint.start_date or datetime.now(timezone.utc)
        await self.db.flush()
        await self.db.refresh(sprint)
        return sprint

    async def complete_sprint(self, sprint_id: int) -> Sprint:
        result = await self.db.execute(select(Sprint).where(Sprint.id == sprint_id))
        sprint = result.scalar_one_or_none()
        if not sprint:
            raise HTTPException(status_code=404, detail="Sprint not found")
        sprint.is_active = False
        sprint.is_completed = True
        sprint.end_date = sprint.end_date or datetime.now(timezone.utc)
        await self.db.flush()
        await self.db.refresh(sprint)
        return sprint
