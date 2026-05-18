from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime
from app.models.link import EntityType


class SearchQuery(BaseModel):
    query: str
    entity_types: Optional[List[EntityType]] = None
    project_key: Optional[str] = None
    author_id: Optional[int] = None
    status: Optional[str] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    staleness: Optional[str] = None  # fresh, aging, stale
    limit: int = 20
    offset: int = 0


class SearchResult(BaseModel):
    entity_type: EntityType
    entity_id: int
    title: str
    snippet: Optional[str] = None
    score: float
    metadata: Optional[dict] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class SearchResponse(BaseModel):
    results: List[SearchResult]
    total: int
    query: str
    took_ms: float
