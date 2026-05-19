from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime
from app.models.document import SensitivityLevel, StalenessStatus, PermissionLevel


# --- Space ---
class SpaceCreate(BaseModel):
    name: str
    description: Optional[str] = None
    sensitivity: SensitivityLevel = SensitivityLevel.INTERNAL


class SpaceResponse(BaseModel):
    id: int
    name: str
    slug: str
    description: Optional[str]
    owner_id: int
    sensitivity: SensitivityLevel
    ai_summary: Optional[str] = None
    ai_summary_updated_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class SpaceUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    sensitivity: Optional[SensitivityLevel] = None


# --- Section ---
class SectionCreate(BaseModel):
    name: str
    description: Optional[str] = None
    space_id: int
    parent_section_id: Optional[int] = None
    order_index: int = 0


class SectionResponse(BaseModel):
    id: int
    name: str
    slug: str
    description: Optional[str]
    space_id: int
    parent_section_id: Optional[int]
    order_index: int
    ai_summary: Optional[str] = None
    ai_summary_updated_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# --- Page ---
class PageCreate(BaseModel):
    title: str
    content: Optional[str] = None
    section_id: int
    parent_page_id: Optional[int] = None
    order_index: int = 0
    sensitivity: SensitivityLevel = SensitivityLevel.INTERNAL


class PageResponse(BaseModel):
    id: int
    title: str
    slug: str
    content: Optional[str]
    content_plain: Optional[str]
    section_id: int
    parent_page_id: Optional[int]
    order_index: int
    author_id: int
    last_edited_by_id: Optional[int]
    sensitivity: SensitivityLevel
    staleness_status: StalenessStatus
    connection_score: float
    last_reviewed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PageUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    parent_page_id: Optional[int] = None
    order_index: Optional[int] = None
    sensitivity: Optional[SensitivityLevel] = None
    change_summary: Optional[str] = None


class PageVersionResponse(BaseModel):
    id: int
    page_id: int
    version_number: int
    title: str
    content: Optional[str]
    author_id: int
    change_summary: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


# --- Page Attachments ---
class PageAttachmentResponse(BaseModel):
    id: int
    page_id: int
    filename: str
    original_filename: str
    file_size: int
    mime_type: str
    uploaded_by_id: int
    created_at: datetime

    class Config:
        from_attributes = True


# --- Page Permissions ---
class PagePermissionCreate(BaseModel):
    page_id: int
    user_id: Optional[int] = None  # None = all users
    permission_level: PermissionLevel


class PagePermissionResponse(BaseModel):
    id: int
    page_id: int
    user_id: Optional[int]
    permission_level: PermissionLevel
    granted_by_id: int
    created_at: datetime

    class Config:
        from_attributes = True


# --- Extended Page Response with Relations ---
class PageDetailResponse(PageResponse):
    attachments: List[PageAttachmentResponse] = []
    permissions: List[PagePermissionResponse] = []
    child_pages: List['PageResponse'] = []

    class Config:
        from_attributes = True
