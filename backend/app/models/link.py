import enum
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Float, Enum as SAEnum, Text
from app.core.database import Base


class EntityType(str, enum.Enum):
    CAPABILITY = "capability"
    FEATURE = "feature"
    EPIC = "epic"
    STORY = "story"
    BUG = "bug"
    SUBTASK = "subtask"
    INITIATIVE = "initiative"
    DESIGN_DOC = "design_doc"
    PAGE = "page"
    PR = "pr"
    COMMIT = "commit"
    BRANCH = "branch"
    TEST_CASE = "test_case"
    RELEASE = "release"
    REPO = "repo"


class LinkType(str, enum.Enum):
    TRACES_TO = "traces_to"
    IMPLEMENTS = "implements"
    TESTED_BY = "tested_by"
    DOCUMENTED_BY = "documented_by"
    BLOCKS = "blocks"
    DEPENDS_ON = "depends_on"
    RELATED_TO = "related_to"
    PARENT_OF = "parent_of"
    CHILD_OF = "child_of"
    CAUSED_BY = "caused_by"
    FIXES = "fixes"


class LinkConfidence(str, enum.Enum):
    MANUAL = "manual"  # User-created
    AI_HIGH = "ai_high"  # AI auto-applied
    AI_MEDIUM = "ai_medium"  # AI suggested, needs confirmation
    AI_LOW = "ai_low"  # AI low-confidence suggestion


class EntityLink(Base):
    """Universal entity graph — the core connectivity engine.
    Every artifact in NexusOps is a node; this table stores edges."""
    __tablename__ = "entity_links"

    id = Column(Integer, primary_key=True, index=True)

    # Source entity
    source_entity_type = Column(SAEnum(EntityType), nullable=False, index=True)
    source_entity_id = Column(Integer, nullable=False, index=True)

    # Target entity
    target_entity_type = Column(SAEnum(EntityType), nullable=False, index=True)
    target_entity_id = Column(Integer, nullable=False, index=True)

    # Link metadata
    link_type = Column(SAEnum(LinkType), nullable=False, index=True)
    confidence = Column(SAEnum(LinkConfidence), default=LinkConfidence.MANUAL)
    confidence_score = Column(Float, nullable=True)  # 0.0 to 1.0 for AI links
    description = Column(Text, nullable=True)

    # Audit
    created_by_id = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    is_stale = Column(Integer, default=0)  # 0=fresh, 1=stale (for staleness detection)
