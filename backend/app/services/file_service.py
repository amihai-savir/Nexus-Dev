"""File upload and management service for page attachments."""
import os
import uuid
import mimetypes
from pathlib import Path
from typing import BinaryIO
from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import PageAttachment, Page
from app.core.config import settings

# File storage configuration
UPLOAD_DIR = Path("uploads/attachments")
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MB
ALLOWED_MIME_TYPES = {
    # Documents
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-powerpoint",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "text/plain",
    "text/csv",
    # Images
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/webp",
    "image/svg+xml",
    # Archives
    "application/zip",
    "application/x-tar",
    "application/gzip",
    # Code
    "text/html",
    "text/css",
    "text/javascript",
    "application/json",
    "application/xml",
}


class FileService:
    def __init__(self, db: AsyncSession):
        self.db = db
        # Ensure upload directory exists
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    async def upload_attachment(
        self, page_id: int, file: UploadFile, user_id: int
    ) -> PageAttachment:
        """Upload a file attachment to a page."""
        # Verify page exists
        result = await self.db.execute(select(Page).where(Page.id == page_id))
        page = result.scalar_one_or_none()
        if not page:
            raise HTTPException(404, "Page not found")

        # Validate file
        if not file.filename:
            raise HTTPException(400, "No filename provided")

        # Read file content
        content = await file.read()
        file_size = len(content)

        if file_size > MAX_FILE_SIZE:
            raise HTTPException(
                413, f"File too large. Maximum size is {MAX_FILE_SIZE // (1024*1024)} MB"
            )

        # Detect MIME type
        mime_type = file.content_type or mimetypes.guess_type(file.filename)[0] or "application/octet-stream"

        if mime_type not in ALLOWED_MIME_TYPES:
            raise HTTPException(
                400, f"File type not allowed: {mime_type}. Allowed types: documents, images, archives, code files"
            )

        # Generate unique filename
        file_ext = Path(file.filename).suffix
        unique_filename = f"{uuid.uuid4().hex}{file_ext}"
        file_path = UPLOAD_DIR / str(page_id) / unique_filename

        # Create page-specific directory
        file_path.parent.mkdir(parents=True, exist_ok=True)

        # Write file
        with open(file_path, "wb") as f:
            f.write(content)

        # Create database record
        attachment = PageAttachment(
            page_id=page_id,
            filename=unique_filename,
            original_filename=file.filename,
            file_path=str(file_path.relative_to(Path.cwd())),
            file_size=file_size,
            mime_type=mime_type,
            uploaded_by_id=user_id,
        )
        self.db.add(attachment)
        await self.db.flush()
        await self.db.refresh(attachment)
        return attachment

    async def get_attachment(self, attachment_id: int) -> PageAttachment:
        """Get attachment metadata."""
        result = await self.db.execute(
            select(PageAttachment).where(PageAttachment.id == attachment_id)
        )
        attachment = result.scalar_one_or_none()
        if not attachment:
            raise HTTPException(404, "Attachment not found")
        return attachment

    async def get_page_attachments(self, page_id: int) -> list[PageAttachment]:
        """Get all attachments for a page."""
        result = await self.db.execute(
            select(PageAttachment)
            .where(PageAttachment.page_id == page_id)
            .order_by(PageAttachment.created_at.desc())
        )
        return list(result.scalars().all())

    async def delete_attachment(self, attachment_id: int, user_id: int):
        """Delete an attachment (file and database record)."""
        attachment = await self.get_attachment(attachment_id)

        # Delete physical file
        file_path = Path(attachment.file_path)
        if file_path.exists():
            file_path.unlink()

        # Delete database record
        await self.db.delete(attachment)
        await self.db.flush()

    def get_file_path(self, attachment: PageAttachment) -> Path:
        """Get the absolute file path for an attachment."""
        return Path(attachment.file_path)
