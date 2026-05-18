from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime
from app.models.document import SensitivityLevel, StalenessStatus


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
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# --- Page ---
class PageCreate(BaseModel):
    title: str
    content: Optional[str] = None
    section_id: int
    sensitivity: SensitivityLevel = SensitivityLevel.INTERNAL


class PageResponse(BaseModel):
    id: int
    title: str
    slug: str
    content: Optional[str]
    content_plain: Optional[str]
    section_id: int
    author_id: int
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
