from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
import io
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.document import (
    SpaceCreate, SpaceResponse, SpaceUpdate,
    SectionCreate, SectionResponse,
    PageCreate, PageResponse, PageUpdate, PageVersionResponse,
    PageAttachmentResponse, PagePermissionCreate, PagePermissionResponse,
    PageDetailResponse,
)
from app.services.document_service import DocumentService
from app.services.file_service import FileService
from app.services.permission_service import PermissionService
from app.services.export_service import ExportService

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


# --- Section / Space AI Summary ---
@router.get("/sections/{section_id}/summary")
async def get_section_summary(
    section_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get executive summary + TOC for a section. Cached; regenerates only when pages change."""
    service = DocumentService(db)
    return await service.get_section_summary(section_id)


@router.get("/spaces/{space_id}/summary")
async def get_space_summary(
    space_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get executive summary + TOC for a space. Cached; regenerates only when pages change."""
    service = DocumentService(db)
    return await service.get_space_summary(space_id)


@router.get("/spaces/{space_id}/export/confluence")
async def export_space_confluence(
    space_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Export a space as a Confluence-compatible HTML ZIP.

    The ZIP has the same structure as a Confluence HTML space export:
      SpaceKey/index.html, SpaceKey/PageSlug_ID.html, SpaceKey/attachments/...
    This can be imported back into Confluence or NexusOps.
    """
    export_service = ExportService(db)
    zip_bytes = await export_service.export_space_confluence_html(space_id)
    return StreamingResponse(
        io.BytesIO(zip_bytes),
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename=space-{space_id}-export.html.zip"},
    )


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


# --- Page Attachments ---
@router.post("/pages/{page_id}/attachments", response_model=PageAttachmentResponse, status_code=201)
async def upload_attachment(
    page_id: int,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Upload a file attachment to a page."""
    perm_service = PermissionService(db)
    from app.models.document import PermissionLevel
    if not await perm_service.check_permission(page_id, user.id, PermissionLevel.EDIT):
        raise HTTPException(403, "You don't have permission to edit this page")
    
    file_service = FileService(db)
    return await file_service.upload_attachment(page_id, file, user.id)


@router.get("/pages/{page_id}/attachments", response_model=List[PageAttachmentResponse])
async def list_attachments(
    page_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """List all attachments for a page."""
    perm_service = PermissionService(db)
    from app.models.document import PermissionLevel
    if not await perm_service.check_permission(page_id, user.id, PermissionLevel.VIEW):
        raise HTTPException(403, "You don't have permission to view this page")
    
    file_service = FileService(db)
    return await file_service.get_page_attachments(page_id)


@router.get("/attachments/{attachment_id}/download")
async def download_attachment(
    attachment_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Download an attachment file."""
    file_service = FileService(db)
    attachment = await file_service.get_attachment(attachment_id)
    
    perm_service = PermissionService(db)
    from app.models.document import PermissionLevel
    if not await perm_service.check_permission(attachment.page_id, user.id, PermissionLevel.VIEW):
        raise HTTPException(403, "You don't have permission to view this page")
    
    file_path = file_service.get_file_path(attachment)
    if not file_path.exists():
        raise HTTPException(404, "File not found on disk")
    
    return FileResponse(
        path=str(file_path),
        filename=attachment.original_filename,
        media_type=attachment.mime_type,
    )


@router.delete("/attachments/{attachment_id}")
async def delete_attachment(
    attachment_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Delete an attachment."""
    file_service = FileService(db)
    attachment = await file_service.get_attachment(attachment_id)
    
    perm_service = PermissionService(db)
    from app.models.document import PermissionLevel
    if not await perm_service.check_permission(attachment.page_id, user.id, PermissionLevel.EDIT):
        raise HTTPException(403, "You don't have permission to edit this page")
    
    await file_service.delete_attachment(attachment_id, user.id)
    return {"message": "Attachment deleted"}


# --- Page Permissions ---
@router.post("/pages/{page_id}/permissions", response_model=PagePermissionResponse, status_code=201)
async def grant_permission(
    page_id: int,
    data: PagePermissionCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Grant a permission to a user for a page."""
    perm_service = PermissionService(db)
    from app.models.document import PermissionLevel
    if not await perm_service.check_permission(page_id, user.id, PermissionLevel.ADMIN):
        raise HTTPException(403, "You don't have permission to manage page permissions")
    
    data.page_id = page_id  # Ensure consistency
    return await perm_service.grant_permission(data, user.id)


@router.get("/pages/{page_id}/permissions", response_model=List[PagePermissionResponse])
async def list_permissions(
    page_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """List all permissions for a page."""
    perm_service = PermissionService(db)
    from app.models.document import PermissionLevel
    if not await perm_service.check_permission(page_id, user.id, PermissionLevel.ADMIN):
        raise HTTPException(403, "You don't have permission to view page permissions")
    
    return await perm_service.get_page_permissions(page_id)


@router.delete("/permissions/{permission_id}")
async def revoke_permission(
    permission_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Revoke a permission."""
    perm_service = PermissionService(db)
    # TODO: Check if user has admin permission on the page
    await perm_service.revoke_permission(permission_id, user.id)
    return {"message": "Permission revoked"}


@router.get("/pages/{page_id}/detail", response_model=PageDetailResponse)
async def get_page_detail(
    page_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get page with all related data (attachments, permissions, child pages)."""
    perm_service = PermissionService(db)
    from app.models.document import PermissionLevel
    if not await perm_service.check_permission(page_id, user.id, PermissionLevel.VIEW):
        raise HTTPException(403, "You don't have permission to view this page")
    
    doc_service = DocumentService(db)
    page = await doc_service.get_page(page_id)
    
    file_service = FileService(db)
    attachments = await file_service.get_page_attachments(page_id)
    
    permissions = await perm_service.get_page_permissions(page_id)
    
    # Get child pages
    from sqlalchemy import select
    from app.models.document import Page
    result = await db.execute(
        select(Page).where(Page.parent_page_id == page_id).order_by(Page.order_index)
    )
    child_pages = list(result.scalars().all())
    
    return PageDetailResponse(
        **page.__dict__,
        attachments=attachments,
        permissions=permissions,
        child_pages=child_pages,
    )
