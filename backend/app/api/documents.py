from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.document import (
    SpaceCreate, SpaceResponse, SpaceUpdate,
    SectionCreate, SectionResponse,
    PageCreate, PageResponse, PageUpdate, PageVersionResponse,
)
from app.services.document_service import DocumentService

router = APIRouter(prefix="/documents", tags=["Documents & Knowledge Hub"])


# --- Spaces ---
@router.post("/spaces", response_model=SpaceResponse, status_code=201)
async def create_space(
    data: SpaceCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = DocumentService(db)
    return await service.create_space(data, user.id)


@router.get("/spaces", response_model=List[SpaceResponse])
async def list_spaces(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = DocumentService(db)
    return await service.get_spaces()


@router.get("/spaces/{space_id}", response_model=SpaceResponse)
async def get_space(
    space_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = DocumentService(db)
    return await service.get_space(space_id)


@router.put("/spaces/{space_id}", response_model=SpaceResponse)
async def update_space(
    space_id: int,
    data: SpaceUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = DocumentService(db)
    return await service.update_space(space_id, data)


@router.delete("/spaces/{space_id}", status_code=204)
async def delete_space(
    space_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = DocumentService(db)
    await service.delete_space(space_id)


# --- Sections ---
@router.post("/sections", response_model=SectionResponse, status_code=201)
async def create_section(
    data: SectionCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = DocumentService(db)
    return await service.create_section(data)


@router.get("/spaces/{space_id}/sections", response_model=List[SectionResponse])
async def list_sections(
    space_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = DocumentService(db)
    return await service.get_sections(space_id)


# --- Pages ---
@router.post("/pages", response_model=PageResponse, status_code=201)
async def create_page(
    data: PageCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = DocumentService(db)
    return await service.create_page(data, user.id)


@router.get("/sections/{section_id}/pages", response_model=List[PageResponse])
async def list_pages(
    section_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = DocumentService(db)
    return await service.get_pages(section_id)


@router.get("/pages/{page_id}", response_model=PageResponse)
async def get_page(
    page_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = DocumentService(db)
    return await service.get_page(page_id)


@router.put("/pages/{page_id}", response_model=PageResponse)
async def update_page(
    page_id: int,
    data: PageUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = DocumentService(db)
    return await service.update_page(page_id, data, user.id)


@router.delete("/pages/{page_id}", status_code=204)
async def delete_page(
    page_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = DocumentService(db)
    await service.delete_page(page_id)


@router.get("/pages/{page_id}/versions", response_model=List[PageVersionResponse])
async def list_page_versions(
    page_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = DocumentService(db)
    return await service.get_page_versions(page_id)
