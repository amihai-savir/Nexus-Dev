from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from app.models.link import EntityType, LinkType, LinkConfidence


class EntityLinkCreate(BaseModel):
    source_entity_type: EntityType
    source_entity_id: int
    target_entity_type: EntityType
    target_entity_id: int
    link_type: LinkType
    confidence: LinkConfidence = LinkConfidence.MANUAL
    confidence_score: Optional[float] = None
    description: Optional[str] = None


class EntityLinkResponse(BaseModel):
    id: int
    source_entity_type: EntityType
    source_entity_id: int
    target_entity_type: EntityType
    target_entity_id: int
    link_type: LinkType
    confidence: LinkConfidence
    confidence_score: Optional[float]
    description: Optional[str]
    created_by_id: int
    is_stale: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TraceResult(BaseModel):
    """Result of a forward/backward trace through the entity graph."""
    entity_type: EntityType
    entity_id: int
    entity_title: Optional[str] = None
    link_type: LinkType
    depth: int
    children: List["TraceResult"] = []


class ConnectionScoreResponse(BaseModel):
    entity_type: EntityType
    entity_id: int
    score: float  # 0.0 to 1.0
    total_links: int
    required_links: int
    missing_link_types: List[str]
    status: str  # "fully_connected", "partially_connected", "orphaned"


class GraphNodeResponse(BaseModel):
    entity_type: EntityType
    entity_id: int
    title: str
    links_count: int


class GraphResponse(BaseModel):
    nodes: List[GraphNodeResponse]
    edges: List[EntityLinkResponse]
