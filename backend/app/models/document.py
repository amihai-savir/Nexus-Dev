import enum
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Float, Enum as SAEnum, JSON, Boolean, BigInteger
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
    ai_summary = Column(Text, nullable=True)  # Cached executive summary + TOC
    ai_summary_updated_at = Column(DateTime(timezone=True), nullable=True)
    pages_hash = Column(String(64), nullable=True)  # Hash of page ids+updated_at to detect changes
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
    ai_summary = Column(Text, nullable=True)  # Cached executive summary + TOC
    ai_summary_updated_at = Column(DateTime(timezone=True), nullable=True)
    pages_hash = Column(String(64), nullable=True)  # Hash of page ids+updated_at to detect changes
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    space = relationship("Space", back_populates="sections")
    pages = relationship("Page", back_populates="section", cascade="all, delete-orphan")


class Page(Base):
    __tablename__ = "pages"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(500), nullable=False)
    slug = Column(String(500), index=True, nullable=False)
    content = Column(Text, nullable=True)  # Rich HTML content from TipTap editor
    content_plain = Column(Text, nullable=True)  # Plain text for search indexing
    section_id = Column(Integer, ForeignKey("sections.id"), nullable=False)
    parent_page_id = Column(Integer, ForeignKey("pages.id"), nullable=True)  # Hierarchical pages
    order_index = Column(Integer, default=0)  # Order within parent/section
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    last_edited_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    sensitivity = Column(SAEnum(SensitivityLevel), default=SensitivityLevel.INTERNAL)
    staleness_status = Column(SAEnum(StalenessStatus), default=StalenessStatus.FRESH)
    connection_score = Column(Float, default=0.0)  # 0.0 to 1.0
    last_reviewed_at = Column(DateTime(timezone=True), nullable=True)
    metadata_ = Column("metadata", JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    section = relationship("Section", back_populates="pages")
    parent_page = relationship("Page", remote_side="Page.id", backref="child_pages")
    versions = relationship("PageVersion", back_populates="page", cascade="all, delete-orphan")
    attachments = relationship("PageAttachment", back_populates="page", cascade="all, delete-orphan")
    permissions = relationship("PagePermission", back_populates="page", cascade="all, delete-orphan")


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


class PageAttachment(Base):
    __tablename__ = "page_attachments"

    id = Column(Integer, primary_key=True, index=True)
    page_id = Column(Integer, ForeignKey("pages.id"), nullable=False)
    filename = Column(String(500), nullable=False)
    original_filename = Column(String(500), nullable=False)
    file_path = Column(String(1000), nullable=False)  # Relative path in storage
    file_size = Column(BigInteger, nullable=False)  # Bytes
    mime_type = Column(String(255), nullable=False)
    uploaded_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    page = relationship("Page", back_populates="attachments")


class PermissionLevel(str, enum.Enum):
    VIEW = "view"  # Can view page
    COMMENT = "comment"  # Can view and comment
    EDIT = "edit"  # Can view, comment, and edit
    ADMIN = "admin"  # Full control including permissions


class PagePermission(Base):
    __tablename__ = "page_permissions"

    id = Column(Integer, primary_key=True, index=True)
    page_id = Column(Integer, ForeignKey("pages.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # Null = applies to all users
    permission_level = Column(SAEnum(PermissionLevel), nullable=False)
    granted_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    page = relationship("Page", back_populates="permissions")
