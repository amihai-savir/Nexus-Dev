from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.link import EntityType
from app.schemas.link import (
    EntityLinkCreate, EntityLinkResponse, ConnectionScoreResponse, TraceResult,
)
from app.services.link_service import LinkService

router = APIRouter(prefix="/links", tags=["Connectivity Engine"])


@router.post("/", response_model=EntityLinkResponse, status_code=201)
async def create_link(
    data: EntityLinkCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = LinkService(db)
    return await service.create_link(data, user.id)


@router.get("/entity/{entity_type}/{entity_id}", response_model=List[EntityLinkResponse])
async def get_entity_links(
    entity_type: EntityType,
    entity_id: int,
    direction: str = Query("both", regex="^(outgoing|incoming|both)$"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = LinkService(db)
    return await service.get_links_for_entity(entity_type, entity_id, direction)


@router.delete("/{link_id}", status_code=204)
async def delete_link(
    link_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = LinkService(db)
    await service.delete_link(link_id)


@router.get("/score/{entity_type}/{entity_id}", response_model=ConnectionScoreResponse)
async def get_connection_score(
    entity_type: EntityType,
    entity_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = LinkService(db)
    return await service.compute_connection_score(entity_type, entity_id)


@router.get("/trace/forward/{entity_type}/{entity_id}", response_model=TraceResult)
async def forward_trace(
    entity_type: EntityType,
    entity_id: int,
    max_depth: int = Query(5, le=10),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = LinkService(db)
    return await service.forward_trace(entity_type, entity_id, max_depth)


@router.get("/trace/backward/{entity_type}/{entity_id}", response_model=TraceResult)
async def backward_trace(
    entity_type: EntityType,
    entity_id: int,
    max_depth: int = Query(5, le=10),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = LinkService(db)
    return await service.backward_trace(entity_type, entity_id, max_depth)
