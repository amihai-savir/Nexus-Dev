import enum
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Float, Enum as SAEnum, JSON, Boolean
from sqlalchemy.orm import relationship
from app.core.database import Base


class WorkItemType(str, enum.Enum):
    INITIATIVE = "initiative"
    EPIC = "epic"
    FEATURE = "feature"
    STORY = "story"
    SUBTASK = "subtask"
    BUG = "bug"


class WorkItemStatus(str, enum.Enum):
    BACKLOG = "backlog"
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    IN_REVIEW = "in_review"
    TESTING = "testing"
    DONE = "done"
    BLOCKED = "blocked"
    CANCELLED = "cancelled"


class WorkItemPriority(str, enum.Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class BoardType(str, enum.Enum):
    SCRUM = "scrum"
    KANBAN = "kanban"


class WorkItem(Base):
    __tablename__ = "work_items"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(50), unique=True, index=True, nullable=False)  # e.g., NX-123
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    item_type = Column(SAEnum(WorkItemType), nullable=False)
    status = Column(SAEnum(WorkItemStatus), default=WorkItemStatus.BACKLOG)
    priority = Column(SAEnum(WorkItemPriority), default=WorkItemPriority.MEDIUM)
    story_points = Column(Integer, nullable=True)
    assignee_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    reporter_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    parent_id = Column(Integer, ForeignKey("work_items.id"), nullable=True)
    sprint_id = Column(Integer, ForeignKey("sprints.id"), nullable=True)
    board_id = Column(Integer, ForeignKey("boards.id"), nullable=True)
    project_key = Column(String(20), index=True, nullable=False)
    connection_score = Column(Float, default=0.0)
    staleness_status = Column(String(20), default="fresh")
    custom_fields = Column(JSON, nullable=True)
    labels = Column(JSON, nullable=True)  # List of label strings
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    parent = relationship("WorkItem", remote_side="WorkItem.id", backref="children")
    sprint = relationship("Sprint", back_populates="work_items")


class Sprint(Base):
    __tablename__ = "sprints"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    goal = Column(Text, nullable=True)
    board_id = Column(Integer, ForeignKey("boards.id"), nullable=False)
    start_date = Column(DateTime(timezone=True), nullable=True)
    end_date = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, default=False)
    is_completed = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    board = relationship("Board", back_populates="sprints")
    work_items = relationship("WorkItem", back_populates="sprint")


class Board(Base):
    __tablename__ = "boards"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    board_type = Column(SAEnum(BoardType), default=BoardType.SCRUM)
    project_key = Column(String(20), index=True, nullable=False)
    columns = Column(JSON, default=lambda: ["Backlog", "To Do", "In Progress", "In Review", "Done"])
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    sprints = relationship("Sprint", back_populates="board", cascade="all, delete-orphan")
