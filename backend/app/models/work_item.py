import enum
from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, DateTime, Text, ForeignKey, Float,
    Enum as SAEnum, JSON, Boolean, UniqueConstraint, Index, Numeric,
)
from sqlalchemy.orm import relationship
from app.core.database import Base


# ── Enums ────────────────────────────────────────────────────────

class WorkItemType(str, enum.Enum):
    THEME = "theme"
    INITIATIVE = "initiative"
    EPIC = "epic"
    FEATURE = "feature"
    STORY = "story"
    BUG = "bug"
    TASK = "task"
    SUBTASK = "subtask"


class WorkItemStatus(str, enum.Enum):
    BACKLOG = "backlog"
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    IN_REVIEW = "in_review"
    TESTING = "testing"
    DONE = "done"
    BLOCKED = "blocked"
    CANCELLED = "cancelled"
    ACTIVE = "active"
    PAUSED = "paused"


class WorkItemPriority(str, enum.Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class LinkType(str, enum.Enum):
    BLOCKS = "blocks"
    IS_BLOCKED_BY = "is_blocked_by"
    RELATES_TO = "relates_to"
    DUPLICATES = "duplicates"
    IS_DUPLICATED_BY = "is_duplicated_by"
    REQUIRES = "requires"
    IS_REQUIRED_BY = "is_required_by"
    TESTS = "tests"
    IS_TESTED_BY = "is_tested_by"


class SeverityLevel(str, enum.Enum):
    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"
    TRIVIAL = "trivial"


class RiskLevel(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class BoardType(str, enum.Enum):
    SCRUM = "scrum"
    KANBAN = "kanban"


# Hierarchy rules: maps child type → allowed parent types
HIERARCHY_RULES: dict[str, list[str]] = {
    "theme":      [],                           # root — no parent required
    "initiative": ["theme"],
    "epic":       ["initiative"],
    "feature":    ["epic"],
    "story":      ["feature"],
    "bug":        ["feature"],
    "task":       ["story", "bug"],
    "subtask":    ["task"],
}


# ── Team ─────────────────────────────────────────────────────────

class Team(Base):
    __tablename__ = "teams"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, unique=True)
    description = Column(Text, nullable=True)
    project_key = Column(String(20), index=True, nullable=True)
    lead_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    members = relationship("TeamMember", back_populates="team", cascade="all, delete-orphan")


class TeamMember(Base):
    __tablename__ = "team_members"
    __table_args__ = (UniqueConstraint("team_id", "user_id"),)

    id = Column(Integer, primary_key=True, index=True)
    team_id = Column(Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role = Column(String(50), default="member")  # lead, member, viewer
    joined_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    team = relationship("Team", back_populates="members")


# ── Work Item (6-level hierarchy) ────────────────────────────────

class WorkItem(Base):
    __tablename__ = "work_items"
    __table_args__ = (
        Index("ix_work_items_project_type", "project_key", "item_type"),
        Index("ix_work_items_parent", "parent_id"),
        Index("ix_work_items_assignee", "assignee_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(50), unique=True, index=True, nullable=False)  # e.g., NX-123
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    item_type = Column(SAEnum(WorkItemType, name="workitemtype", create_constraint=True), nullable=False)
    status = Column(SAEnum(WorkItemStatus, name="workitemstatus"), default=WorkItemStatus.BACKLOG)
    priority = Column(SAEnum(WorkItemPriority, name="workitempriority"), default=WorkItemPriority.MEDIUM)

    # Hierarchy
    parent_id = Column(Integer, ForeignKey("work_items.id", ondelete="SET NULL"), nullable=True)
    hierarchy_path = Column(Text, nullable=True)  # e.g., "1/5/12/45"

    # Ownership
    assignee_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    reporter_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    team_id = Column(Integer, ForeignKey("teams.id"), nullable=True)

    # Planning
    story_points = Column(Integer, nullable=True)
    time_estimate_minutes = Column(Integer, nullable=True)
    time_logged_minutes = Column(Integer, default=0)
    sprint_id = Column(Integer, ForeignKey("sprints.id"), nullable=True)
    board_id = Column(Integer, ForeignKey("boards.id"), nullable=True)
    project_key = Column(String(20), index=True, nullable=False)

    # Dates
    start_date = Column(DateTime(timezone=True), nullable=True)
    due_date = Column(DateTime(timezone=True), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    # Rich fields per spec
    acceptance_criteria = Column(Text, nullable=True)
    business_value_statement = Column(Text, nullable=True)
    strategic_objective = Column(Text, nullable=True)  # Theme
    problem_statement = Column(Text, nullable=True)     # Initiative
    success_metrics = Column(JSON, nullable=True)       # Initiative — Array[String]
    user_value_statement = Column(Text, nullable=True)  # Feature
    definition_of_done = Column(JSON, nullable=True)    # Story — checklist items
    severity = Column(SAEnum(SeverityLevel, name="severitylevel"), nullable=True)  # Bug
    environment = Column(String(200), nullable=True)    # Bug
    browser_os = Column(String(200), nullable=True)     # Bug
    root_cause = Column(Text, nullable=True)            # Bug

    # Classification
    product_area = Column(String(100), nullable=True)
    risk_level = Column(SAEnum(RiskLevel, name="risklevel"), nullable=True)
    labels = Column(JSON, nullable=True)  # Array[String]
    color_label = Column(String(20), nullable=True)  # Theme visual grouping
    target_quarter = Column(String(20), nullable=True)  # Initiative
    release_version = Column(String(50), nullable=True)
    fix_version = Column(String(50), nullable=True)

    # Budget (Initiative)
    budget = Column(Numeric(12, 2), nullable=True)

    # Computed / governance
    progress_pct = Column(Float, default=0.0)
    connection_score = Column(Float, default=0.0)
    staleness_status = Column(String(20), default="fresh")
    ai_summary = Column(Text, nullable=True)  # AI-generated summary of child progress

    # Extensibility
    custom_fields = Column(JSON, nullable=True)
    checklist = Column(JSON, nullable=True)  # Task checklist items

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    # Relationships
    parent = relationship("WorkItem", remote_side="WorkItem.id", backref="children")
    sprint = relationship("Sprint", back_populates="work_items")
    comments = relationship("WorkItemComment", back_populates="work_item", cascade="all, delete-orphan",
                            order_by="WorkItemComment.created_at")
    attachments = relationship("WorkItemAttachment", back_populates="work_item", cascade="all, delete-orphan")
    watchers_rel = relationship("WorkItemWatcher", back_populates="work_item", cascade="all, delete-orphan")
    activity = relationship("ActivityLog", back_populates="work_item", cascade="all, delete-orphan",
                            order_by="ActivityLog.created_at.desc()")
    links_out = relationship("WorkItemLink", foreign_keys="WorkItemLink.source_id",
                             back_populates="source", cascade="all, delete-orphan")
    links_in = relationship("WorkItemLink", foreign_keys="WorkItemLink.target_id",
                            back_populates="target", cascade="all, delete-orphan")
    ai_suggestions = relationship("AISuggestion", back_populates="work_item", cascade="all, delete-orphan")


# ── Comments ─────────────────────────────────────────────────────

class WorkItemComment(Base):
    __tablename__ = "work_item_comments"

    id = Column(Integer, primary_key=True, index=True)
    work_item_id = Column(Integer, ForeignKey("work_items.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    body = Column(Text, nullable=False)
    parent_comment_id = Column(Integer, ForeignKey("work_item_comments.id"), nullable=True)  # threading
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    work_item = relationship("WorkItem", back_populates="comments")
    replies = relationship("WorkItemComment", backref="parent_comment",
                           remote_side="WorkItemComment.id")


# ── Attachments ──────────────────────────────────────────────────

class WorkItemAttachment(Base):
    __tablename__ = "work_item_attachments"

    id = Column(Integer, primary_key=True, index=True)
    work_item_id = Column(Integer, ForeignKey("work_items.id", ondelete="CASCADE"), nullable=False, index=True)
    file_name = Column(String(500), nullable=False)
    file_url = Column(Text, nullable=False)
    file_size = Column(Integer, nullable=True)
    content_type = Column(String(100), nullable=True)
    uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    work_item = relationship("WorkItem", back_populates="attachments")


# ── Watchers ─────────────────────────────────────────────────────

class WorkItemWatcher(Base):
    __tablename__ = "work_item_watchers"
    __table_args__ = (UniqueConstraint("work_item_id", "user_id"),)

    id = Column(Integer, primary_key=True, index=True)
    work_item_id = Column(Integer, ForeignKey("work_items.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    work_item = relationship("WorkItem", back_populates="watchers_rel")


# ── Activity Log ─────────────────────────────────────────────────

class ActivityLog(Base):
    __tablename__ = "activity_log"

    id = Column(Integer, primary_key=True, index=True)
    work_item_id = Column(Integer, ForeignKey("work_items.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    field_changed = Column(String(100), nullable=False)
    old_value = Column(Text, nullable=True)
    new_value = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    work_item = relationship("WorkItem", back_populates="activity")


# ── Work Item Links (dependencies) ──────────────────────────────

class WorkItemLink(Base):
    __tablename__ = "work_item_links"
    __table_args__ = (UniqueConstraint("source_id", "target_id", "link_type"),)

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("work_items.id", ondelete="CASCADE"), nullable=False, index=True)
    target_id = Column(Integer, ForeignKey("work_items.id", ondelete="CASCADE"), nullable=False, index=True)
    link_type = Column(SAEnum(LinkType, name="wilinktype"), nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    source = relationship("WorkItem", foreign_keys=[source_id], back_populates="links_out")
    target = relationship("WorkItem", foreign_keys=[target_id], back_populates="links_in")


# ── AI Suggestions ───────────────────────────────────────────────

class AISuggestion(Base):
    __tablename__ = "ai_suggestions"

    id = Column(Integer, primary_key=True, index=True)
    work_item_id = Column(Integer, ForeignKey("work_items.id", ondelete="CASCADE"), nullable=False, index=True)
    suggestion_type = Column(String(50), nullable=False)  # story_writer, ac_generator, decomposer, etc.
    content = Column(Text, nullable=False)
    accepted = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    work_item = relationship("WorkItem", back_populates="ai_suggestions")


# ── Sprint ───────────────────────────────────────────────────────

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
    velocity = Column(Integer, nullable=True)  # completed story points
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    board = relationship("Board", back_populates="sprints")
    work_items = relationship("WorkItem", back_populates="sprint")


# ── Board ────────────────────────────────────────────────────────

class Board(Base):
    __tablename__ = "boards"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    board_type = Column(SAEnum(BoardType), default=BoardType.SCRUM)
    project_key = Column(String(20), index=True, nullable=False)
    columns = Column(JSON, default=lambda: ["Backlog", "To Do", "In Progress", "In Review", "Done"])
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    sprints = relationship("Sprint", back_populates="board", cascade="all, delete-orphan")
