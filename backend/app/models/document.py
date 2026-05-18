import enum
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Float, Enum as SAEnum, JSON
from sqlalchemy.orm import relationship
from app.core.database import Base


class SensitivityLevel(str, enum.Enum):
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"


class StalenessStatus(str, enum.Enum):
    FRESH = "fresh"
    AGING = "aging"
    STALE = "stale"


class Space(Base):
    __tablename__ = "spaces"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    slug = Column(String(255), unique=True, index=True, nullable=False)
    description = Column(Text, nullable=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    sensitivity = Column(SAEnum(SensitivityLevel), default=SensitivityLevel.INTERNAL)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    sections = relationship("Section", back_populates="space", cascade="all, delete-orphan")


class Section(Base):
    __tablename__ = "sections"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    slug = Column(String(255), index=True, nullable=False)
    description = Column(Text, nullable=True)
    space_id = Column(Integer, ForeignKey("spaces.id"), nullable=False)
    parent_section_id = Column(Integer, ForeignKey("sections.id"), nullable=True)
    order_index = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    space = relationship("Space", back_populates="sections")
    pages = relationship("Page", back_populates="section", cascade="all, delete-orphan")


class Page(Base):
    __tablename__ = "pages"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(500), nullable=False)
    slug = Column(String(500), index=True, nullable=False)
    content = Column(Text, nullable=True)  # JSON block-based content
    content_plain = Column(Text, nullable=True)  # Plain text for search indexing
    section_id = Column(Integer, ForeignKey("sections.id"), nullable=False)
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    sensitivity = Column(SAEnum(SensitivityLevel), default=SensitivityLevel.INTERNAL)
    staleness_status = Column(SAEnum(StalenessStatus), default=StalenessStatus.FRESH)
    connection_score = Column(Float, default=0.0)  # 0.0 to 1.0
    last_reviewed_at = Column(DateTime(timezone=True), nullable=True)
    metadata_ = Column("metadata", JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    section = relationship("Section", back_populates="pages")
    versions = relationship("PageVersion", back_populates="page", cascade="all, delete-orphan")


class PageVersion(Base):
    __tablename__ = "page_versions"

    id = Column(Integer, primary_key=True, index=True)
    page_id = Column(Integer, ForeignKey("pages.id"), nullable=False)
    version_number = Column(Integer, nullable=False)
    title = Column(String(500), nullable=False)
    content = Column(Text, nullable=True)
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    change_summary = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    page = relationship("Page", back_populates="versions")
