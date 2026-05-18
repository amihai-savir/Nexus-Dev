from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from sqlalchemy.orm import selectinload
from fastapi import HTTPException
from typing import List, Optional
from datetime import datetime, timezone
from app.models.work_item import (
    WorkItem, Sprint, Board, Team, TeamMember,
    WorkItemComment, WorkItemAttachment, WorkItemWatcher,
    ActivityLog, WorkItemLink, AISuggestion,
    WorkItemStatus, WorkItemType, HIERARCHY_RULES,
)
from app.schemas.work_item import (
    WorkItemCreate, WorkItemUpdate, WorkItemStatusTransition,
    SprintCreate, BoardCreate,
    CommentCreate, CommentUpdate, WorkItemLinkCreate,
    TeamCreate, TeamMemberAdd,
    HierarchyTreeNode, WorkItemDetailResponse,
    CommentResponse, AttachmentResponse, ActivityResponse,
    WorkItemLinkResponse, WorkItemBrief,
)

import logging

logger = logging.getLogger("nexusops.work")


class WorkItemService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Key Generation ───────────────────────────────────────────

    async def _generate_key(self, project_key: str) -> str:
        result = await self.db.execute(
            select(func.count(WorkItem.id)).where(WorkItem.project_key == project_key)
        )
        count = result.scalar() or 0
        return f"{project_key}-{count + 1}"

    # ── Hierarchy Enforcement ────────────────────────────────────

    async def _validate_hierarchy(self, item_type: str, parent_id: Optional[int]) -> None:
        """Enforce the 6-level hierarchy rules at creation time."""
        allowed = HIERARCHY_RULES.get(item_type, [])

        # Themes can have no parent
        if not allowed:
            if parent_id is not None:
                raise HTTPException(400, f"Item type '{item_type}' must be a root item (no parent).")
            return

        # Everything else MUST have a parent
        if parent_id is None:
            raise HTTPException(
                400,
                f"Item type '{item_type}' requires a parent of type: {', '.join(allowed)}. "
                "No orphan items allowed."
            )

        parent = await self._get_item(parent_id)
        parent_type = parent.item_type.value if hasattr(parent.item_type, 'value') else parent.item_type
        if parent_type not in allowed:
            raise HTTPException(
                400,
                f"Invalid parent: '{item_type}' must have a parent of type "
                f"{', '.join(allowed)}, but got '{parent_type}'."
            )

    async def _build_hierarchy_path(self, parent_id: Optional[int]) -> str:
        """Build hierarchy_path string by walking up the tree."""
        parts: list[str] = []
        current_id = parent_id
        while current_id is not None:
            result = await self.db.execute(
                select(WorkItem.id, WorkItem.parent_id).where(WorkItem.id == current_id)
            )
            row = result.one_or_none()
            if not row:
                break
            parts.append(str(row[0]))
            current_id = row[1]
        parts.reverse()
        return "/".join(parts) if parts else ""

    # ── Activity Logging ─────────────────────────────────────────

    async def _log_change(self, work_item_id: int, user_id: int,
                          field: str, old_val, new_val) -> None:
        log = ActivityLog(
            work_item_id=work_item_id,
            user_id=user_id,
            field_changed=field,
            old_value=str(old_val) if old_val is not None else None,
            new_value=str(new_val) if new_val is not None else None,
        )
        self.db.add(log)

    # ── Rollup Engine ────────────────────────────────────────────

    async def _rollup_progress(self, item_id: int) -> None:
        """Recompute progress_pct for an item based on children, then recurse up."""
        result = await self.db.execute(
            select(WorkItem).where(WorkItem.parent_id == item_id)
        )
        children = list(result.scalars().all())

        if not children:
            return

        total = len(children)
        done = sum(1 for c in children
                   if c.status in (WorkItemStatus.DONE, WorkItemStatus.CANCELLED))
        pct = round((done / total) * 100, 1) if total else 0.0

        item = await self._get_item(item_id)
        item.progress_pct = pct

        # Rollup story points
        sp_sum = sum(c.story_points or 0 for c in children)
        if item.item_type.value in ("epic", "feature", "initiative"):
            item.story_points = sp_sum

        # Rollup time logged
        tl_sum = sum(c.time_logged_minutes or 0 for c in children)
        if item.item_type.value in ("story", "bug", "feature"):
            item.time_logged_minutes = tl_sum

        await self.db.flush()

        # Recurse up
        if item.parent_id:
            await self._rollup_progress(item.parent_id)

    async def _cascade_status_check(self, parent_id: int) -> None:
        """Auto-set parent Done if ALL children are Done/Cancelled."""
        result = await self.db.execute(
            select(WorkItem).where(WorkItem.parent_id == parent_id)
        )
        children = list(result.scalars().all())
        if not children:
            return

        all_done = all(
            c.status in (WorkItemStatus.DONE, WorkItemStatus.CANCELLED)
            for c in children
        )
        if all_done:
            parent = await self._get_item(parent_id)
            if parent.status != WorkItemStatus.DONE:
                parent.status = WorkItemStatus.DONE
                parent.resolved_at = datetime.now(timezone.utc)
                logger.info(f"Auto-closed {parent.key} — all children Done")

    # ── Work Items CRUD ──────────────────────────────────────────

    async def _get_item(self, item_id: int) -> WorkItem:
        result = await self.db.execute(select(WorkItem).where(WorkItem.id == item_id))
        item = result.scalar_one_or_none()
        if not item:
            raise HTTPException(404, "Work item not found")
        return item

    async def create_work_item(self, data: WorkItemCreate, reporter_id: int) -> WorkItem:
        # Enforce hierarchy
        await self._validate_hierarchy(data.item_type.value, data.parent_id)

        key = await self._generate_key(data.project_key)
        hierarchy_path = await self._build_hierarchy_path(data.parent_id)

        item = WorkItem(
            key=key,
            title=data.title,
            description=data.description,
            item_type=data.item_type,
            priority=data.priority,
            parent_id=data.parent_id,
            hierarchy_path=hierarchy_path,
            reporter_id=reporter_id,
            project_key=data.project_key,
            # Planning
            story_points=data.story_points,
            time_estimate_minutes=data.time_estimate_minutes,
            assignee_id=data.assignee_id,
            team_id=data.team_id,
            sprint_id=data.sprint_id,
            board_id=data.board_id,
            # Dates
            start_date=data.start_date,
            due_date=data.due_date,
            # Rich fields
            acceptance_criteria=data.acceptance_criteria,
            business_value_statement=data.business_value_statement,
            strategic_objective=data.strategic_objective,
            problem_statement=data.problem_statement,
            success_metrics=data.success_metrics,
            user_value_statement=data.user_value_statement,
            definition_of_done=data.definition_of_done,
            severity=data.severity,
            environment=data.environment,
            browser_os=data.browser_os,
            # Classification
            product_area=data.product_area,
            risk_level=data.risk_level,
            labels=data.labels,
            color_label=data.color_label,
            target_quarter=data.target_quarter,
            release_version=data.release_version,
            fix_version=data.fix_version,
            budget=data.budget,
            # Extensibility
            custom_fields=data.custom_fields,
            checklist=data.checklist,
        )
        self.db.add(item)
        await self.db.flush()

        # Update hierarchy_path to include self
        item.hierarchy_path = f"{hierarchy_path}/{item.id}" if hierarchy_path else str(item.id)

        # Log creation
        await self._log_change(item.id, reporter_id, "created", None, item.key)

        # Auto-add reporter as watcher
        self.db.add(WorkItemWatcher(work_item_id=item.id, user_id=reporter_id))

        await self.db.flush()
        await self.db.refresh(item)

        # Rollup parent
        if item.parent_id:
            await self._rollup_progress(item.parent_id)

        return item

    async def get_work_items(
        self,
        project_key: Optional[str] = None,
        item_type: Optional[str] = None,
        status_filter: Optional[str] = None,
        assignee_id: Optional[int] = None,
        sprint_id: Optional[int] = None,
        parent_id: Optional[int] = None,
        search: Optional[str] = None,
        labels: Optional[List[str]] = None,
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
        if parent_id is not None:
            query = query.where(WorkItem.parent_id == parent_id)
        if search:
            query = query.where(
                or_(
                    WorkItem.title.ilike(f"%{search}%"),
                    WorkItem.key.ilike(f"%{search}%"),
                    WorkItem.description.ilike(f"%{search}%"),
                )
            )
        query = query.order_by(WorkItem.created_at.desc()).limit(limit).offset(offset)
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get_work_item(self, item_id: int) -> WorkItem:
        return await self._get_item(item_id)

    async def get_work_item_by_key(self, key: str) -> WorkItem:
        result = await self.db.execute(select(WorkItem).where(WorkItem.key == key))
        item = result.scalar_one_or_none()
        if not item:
            raise HTTPException(404, "Work item not found")
        return item

    async def get_work_item_detail(self, item_id: int, user_id: int) -> dict:
        """Return full detail including comments, attachments, activity, links, watchers, children."""
        item = await self._get_item(item_id)

        # Children
        children_res = await self.db.execute(
            select(WorkItem).where(WorkItem.parent_id == item_id)
            .order_by(WorkItem.created_at)
        )
        children = list(children_res.scalars().all())

        # Comments
        comments_res = await self.db.execute(
            select(WorkItemComment).where(WorkItemComment.work_item_id == item_id)
            .order_by(WorkItemComment.created_at)
        )
        comments = list(comments_res.scalars().all())

        # Attachments
        attach_res = await self.db.execute(
            select(WorkItemAttachment).where(WorkItemAttachment.work_item_id == item_id)
        )
        attachments = list(attach_res.scalars().all())

        # Activity
        activity_res = await self.db.execute(
            select(ActivityLog).where(ActivityLog.work_item_id == item_id)
            .order_by(ActivityLog.created_at.desc()).limit(50)
        )
        activity = list(activity_res.scalars().all())

        # Links
        links_res = await self.db.execute(
            select(WorkItemLink).where(
                or_(WorkItemLink.source_id == item_id, WorkItemLink.target_id == item_id)
            )
        )
        links = list(links_res.scalars().all())

        # Watchers
        watchers_res = await self.db.execute(
            select(WorkItemWatcher.user_id).where(WorkItemWatcher.work_item_id == item_id)
        )
        watcher_ids = [r[0] for r in watchers_res.all()]

        return {
            **{c.key: getattr(item, c.key) for c in item.__table__.columns},
            "children_count": len(children),
            "comments": [CommentResponse.model_validate(c) for c in comments],
            "attachments_list": [AttachmentResponse.model_validate(a) for a in attachments],
            "activity_list": [ActivityResponse.model_validate(a) for a in activity],
            "links": [WorkItemLinkResponse.model_validate(l) for l in links],
            "watchers": watcher_ids,
            "children": [WorkItemBrief.model_validate(c) for c in children],
        }

    async def update_work_item(self, item_id: int, data: WorkItemUpdate,
                                user_id: int = 0) -> WorkItem:
        item = await self._get_item(item_id)
        update_data = data.model_dump(exclude_unset=True)

        # If changing parent, validate hierarchy
        if "parent_id" in update_data:
            item_type = item.item_type.value if hasattr(item.item_type, 'value') else item.item_type
            await self._validate_hierarchy(item_type, update_data["parent_id"])

        for field, value in update_data.items():
            old = getattr(item, field, None)
            if old != value:
                if user_id:
                    await self._log_change(item_id, user_id, field, old, value)
                setattr(item, field, value)

        await self.db.flush()
        await self.db.refresh(item)

        # Rollup parent chain
        if item.parent_id:
            await self._rollup_progress(item.parent_id)

        return item

    async def transition_status(
        self, item_id: int, transition: WorkItemStatusTransition,
        user_id: int = 0
    ) -> dict:
        """Transition work item status with hierarchy enforcement."""
        item = await self._get_item(item_id)
        old_status = item.status

        # Governance checks for Done
        violations: List[str] = []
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

        if user_id:
            await self._log_change(item_id, user_id, "status",
                                    old_status.value if hasattr(old_status, 'value') else old_status,
                                    transition.new_status.value)

        await self.db.flush()
        await self.db.refresh(item)

        # Cascade: check if parent should auto-close
        if item.parent_id:
            await self._cascade_status_check(item.parent_id)
            await self._rollup_progress(item.parent_id)

        return {
            "success": True,
            "blocked": False,
            "old_status": old_status,
            "new_status": item.status,
            "item": item,
        }

    async def _check_completion_rules(self, item: WorkItem) -> List[str]:
        """Check governance rules for completing an item."""
        violations: List[str] = []
        item_type = item.item_type.value if hasattr(item.item_type, 'value') else item.item_type

        # All children must be Done/Cancelled
        children_res = await self.db.execute(
            select(WorkItem).where(WorkItem.parent_id == item.id)
        )
        children = list(children_res.scalars().all())
        open_children = [
            c for c in children
            if c.status not in (WorkItemStatus.DONE, WorkItemStatus.CANCELLED)
        ]
        if open_children:
            keys = ", ".join(c.key for c in open_children[:5])
            violations.append(f"{item.key}: {len(open_children)} child item(s) still open: {keys}")

        # Story/Bug: warn if no story points
        if item_type in ("story", "bug") and not item.story_points:
            violations.append(f"{item.key}: No story points assigned.")

        # Story: warn if no acceptance criteria
        if item_type == "story" and not item.acceptance_criteria:
            violations.append(f"{item.key}: No acceptance criteria defined.")

        return violations

    async def delete_work_item(self, item_id: int) -> None:
        item = await self._get_item(item_id)
        parent_id = item.parent_id
        await self.db.delete(item)
        await self.db.flush()
        if parent_id:
            await self._rollup_progress(parent_id)

    # ── Hierarchy Tree ───────────────────────────────────────────

    async def get_hierarchy_tree(self, project_key: str,
                                  root_type: Optional[str] = None) -> List[dict]:
        """Build a full hierarchy tree for a project."""
        # Get all items for the project
        query = select(WorkItem).where(WorkItem.project_key == project_key)
        if root_type:
            # Start from specific level
            pass
        result = await self.db.execute(query.order_by(WorkItem.created_at))
        items = list(result.scalars().all())

        # Build lookup
        by_id: dict[int, dict] = {}
        for it in items:
            by_id[it.id] = {
                "id": it.id,
                "key": it.key,
                "title": it.title,
                "item_type": it.item_type.value if hasattr(it.item_type, 'value') else it.item_type,
                "status": it.status.value if hasattr(it.status, 'value') else it.status,
                "priority": it.priority.value if hasattr(it.priority, 'value') else it.priority,
                "assignee_id": it.assignee_id,
                "story_points": it.story_points,
                "progress_pct": it.progress_pct or 0.0,
                "parent_id": it.parent_id,
                "children": [],
            }

        # Assemble tree
        roots: list[dict] = []
        for node in by_id.values():
            pid = node["parent_id"]
            if pid and pid in by_id:
                by_id[pid]["children"].append(node)
            else:
                roots.append(node)

        return roots

    # ── Children count helper (for list responses) ───────────────

    async def _children_count(self, item_id: int) -> int:
        result = await self.db.execute(
            select(func.count(WorkItem.id)).where(WorkItem.parent_id == item_id)
        )
        return result.scalar() or 0

    # ── Comments ─────────────────────────────────────────────────

    async def add_comment(self, item_id: int, data: CommentCreate,
                           author_id: int) -> WorkItemComment:
        await self._get_item(item_id)  # ensure exists
        comment = WorkItemComment(
            work_item_id=item_id,
            author_id=author_id,
            body=data.body,
            parent_comment_id=data.parent_comment_id,
        )
        self.db.add(comment)
        await self._log_change(item_id, author_id, "comment_added", None, data.body[:100])
        await self.db.flush()
        await self.db.refresh(comment)
        return comment

    async def get_comments(self, item_id: int) -> List[WorkItemComment]:
        result = await self.db.execute(
            select(WorkItemComment)
            .where(WorkItemComment.work_item_id == item_id)
            .order_by(WorkItemComment.created_at)
        )
        return list(result.scalars().all())

    async def update_comment(self, comment_id: int, data: CommentUpdate,
                              user_id: int) -> WorkItemComment:
        result = await self.db.execute(
            select(WorkItemComment).where(WorkItemComment.id == comment_id)
        )
        comment = result.scalar_one_or_none()
        if not comment:
            raise HTTPException(404, "Comment not found")
        if comment.author_id != user_id:
            raise HTTPException(403, "Can only edit your own comments")
        comment.body = data.body
        await self.db.flush()
        await self.db.refresh(comment)
        return comment

    async def delete_comment(self, comment_id: int, user_id: int) -> None:
        result = await self.db.execute(
            select(WorkItemComment).where(WorkItemComment.id == comment_id)
        )
        comment = result.scalar_one_or_none()
        if not comment:
            raise HTTPException(404, "Comment not found")
        await self.db.delete(comment)

    # ── Attachments ──────────────────────────────────────────────

    async def add_attachment(self, item_id: int, file_name: str, file_url: str,
                              file_size: int, content_type: str,
                              user_id: int) -> WorkItemAttachment:
        await self._get_item(item_id)
        att = WorkItemAttachment(
            work_item_id=item_id,
            file_name=file_name,
            file_url=file_url,
            file_size=file_size,
            content_type=content_type,
            uploaded_by=user_id,
        )
        self.db.add(att)
        await self._log_change(item_id, user_id, "attachment_added", None, file_name)
        await self.db.flush()
        await self.db.refresh(att)
        return att

    async def get_attachments(self, item_id: int) -> List[WorkItemAttachment]:
        result = await self.db.execute(
            select(WorkItemAttachment).where(WorkItemAttachment.work_item_id == item_id)
        )
        return list(result.scalars().all())

    async def delete_attachment(self, attachment_id: int) -> None:
        result = await self.db.execute(
            select(WorkItemAttachment).where(WorkItemAttachment.id == attachment_id)
        )
        att = result.scalar_one_or_none()
        if not att:
            raise HTTPException(404, "Attachment not found")
        await self.db.delete(att)

    # ── Watchers ─────────────────────────────────────────────────

    async def add_watcher(self, item_id: int, user_id: int) -> None:
        await self._get_item(item_id)
        existing = await self.db.execute(
            select(WorkItemWatcher).where(
                WorkItemWatcher.work_item_id == item_id,
                WorkItemWatcher.user_id == user_id,
            )
        )
        if existing.scalar_one_or_none():
            return  # already watching
        self.db.add(WorkItemWatcher(work_item_id=item_id, user_id=user_id))
        await self.db.flush()

    async def remove_watcher(self, item_id: int, user_id: int) -> None:
        result = await self.db.execute(
            select(WorkItemWatcher).where(
                WorkItemWatcher.work_item_id == item_id,
                WorkItemWatcher.user_id == user_id,
            )
        )
        w = result.scalar_one_or_none()
        if w:
            await self.db.delete(w)

    async def get_watchers(self, item_id: int) -> List[int]:
        result = await self.db.execute(
            select(WorkItemWatcher.user_id).where(WorkItemWatcher.work_item_id == item_id)
        )
        return [r[0] for r in result.all()]

    # ── Links (Dependencies) ─────────────────────────────────────

    async def add_link(self, source_id: int, data: WorkItemLinkCreate,
                        user_id: int) -> WorkItemLink:
        await self._get_item(source_id)
        await self._get_item(data.target_id)
        link = WorkItemLink(
            source_id=source_id,
            target_id=data.target_id,
            link_type=data.link_type,
            created_by=user_id,
        )
        self.db.add(link)
        await self._log_change(source_id, user_id, "link_added", None,
                                f"{data.link_type.value} → #{data.target_id}")
        await self.db.flush()
        await self.db.refresh(link)
        return link

    async def get_links(self, item_id: int) -> List[WorkItemLink]:
        result = await self.db.execute(
            select(WorkItemLink).where(
                or_(WorkItemLink.source_id == item_id, WorkItemLink.target_id == item_id)
            )
        )
        return list(result.scalars().all())

    async def delete_link(self, link_id: int) -> None:
        result = await self.db.execute(
            select(WorkItemLink).where(WorkItemLink.id == link_id)
        )
        link = result.scalar_one_or_none()
        if not link:
            raise HTTPException(404, "Link not found")
        await self.db.delete(link)

    # ── Activity Log ─────────────────────────────────────────────

    async def get_activity(self, item_id: int, limit: int = 50) -> List[ActivityLog]:
        result = await self.db.execute(
            select(ActivityLog)
            .where(ActivityLog.work_item_id == item_id)
            .order_by(ActivityLog.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    # ── Boards ───────────────────────────────────────────────────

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
            raise HTTPException(404, "Board not found")
        return board

    # ── Sprints ──────────────────────────────────────────────────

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
            raise HTTPException(404, "Sprint not found")
        sprint.is_active = True
        sprint.start_date = sprint.start_date or datetime.now(timezone.utc)
        await self.db.flush()
        await self.db.refresh(sprint)
        return sprint

    async def complete_sprint(self, sprint_id: int) -> Sprint:
        result = await self.db.execute(select(Sprint).where(Sprint.id == sprint_id))
        sprint = result.scalar_one_or_none()
        if not sprint:
            raise HTTPException(404, "Sprint not found")
        sprint.is_active = False
        sprint.is_completed = True
        sprint.end_date = sprint.end_date or datetime.now(timezone.utc)

        # Calculate velocity
        items_res = await self.db.execute(
            select(WorkItem).where(
                WorkItem.sprint_id == sprint_id,
                WorkItem.status == WorkItemStatus.DONE,
            )
        )
        done_items = list(items_res.scalars().all())
        sprint.velocity = sum(i.story_points or 0 for i in done_items)

        await self.db.flush()
        await self.db.refresh(sprint)
        return sprint

    # ── Teams ────────────────────────────────────────────────────

    async def create_team(self, data: TeamCreate) -> Team:
        team = Team(
            name=data.name,
            description=data.description,
            project_key=data.project_key,
            lead_id=data.lead_id,
        )
        self.db.add(team)
        await self.db.flush()
        await self.db.refresh(team)
        return team

    async def get_teams(self, project_key: Optional[str] = None) -> List[Team]:
        query = select(Team)
        if project_key:
            query = query.where(Team.project_key == project_key)
        result = await self.db.execute(query.order_by(Team.name))
        return list(result.scalars().all())

    async def add_team_member(self, team_id: int, data: TeamMemberAdd) -> TeamMember:
        tm = TeamMember(team_id=team_id, user_id=data.user_id, role=data.role)
        self.db.add(tm)
        await self.db.flush()
        await self.db.refresh(tm)
        return tm

    async def remove_team_member(self, team_id: int, user_id: int) -> None:
        result = await self.db.execute(
            select(TeamMember).where(
                TeamMember.team_id == team_id,
                TeamMember.user_id == user_id,
            )
        )
        tm = result.scalar_one_or_none()
        if tm:
            await self.db.delete(tm)
