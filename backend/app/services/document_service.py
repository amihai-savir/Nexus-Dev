from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from fastapi import HTTPException, status
from typing import List, Optional
from slugify import slugify
from app.models.document import Space, Section, Page, PageVersion
from app.schemas.document import (
    SpaceCreate, SpaceUpdate, SectionCreate, PageCreate, PageUpdate,
)


class DocumentService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # --- Spaces ---
    async def create_space(self, data: SpaceCreate, owner_id: int) -> Space:
        slug = slugify(data.name)
        # Ensure unique slug
        result = await self.db.execute(select(Space).where(Space.slug == slug))
        if result.scalar_one_or_none():
            slug = f"{slug}-{owner_id}"

        space = Space(
            name=data.name,
            slug=slug,
            description=data.description,
            owner_id=owner_id,
            sensitivity=data.sensitivity,
        )
        self.db.add(space)
        await self.db.flush()
        await self.db.refresh(space)
        return space

    async def get_spaces(self) -> List[Space]:
        result = await self.db.execute(select(Space).order_by(Space.name))
        return list(result.scalars().all())

    async def get_space(self, space_id: int) -> Space:
        result = await self.db.execute(select(Space).where(Space.id == space_id))
        space = result.scalar_one_or_none()
        if not space:
            raise HTTPException(status_code=404, detail="Space not found")
        return space

    async def update_space(self, space_id: int, data: SpaceUpdate) -> Space:
        space = await self.get_space(space_id)
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(space, field, value)
        await self.db.flush()
        await self.db.refresh(space)
        return space

    async def delete_space(self, space_id: int) -> None:
        space = await self.get_space(space_id)
        await self.db.delete(space)

    # --- Sections ---
    async def create_section(self, data: SectionCreate) -> Section:
        slug = slugify(data.name)
        section = Section(
            name=data.name,
            slug=slug,
            description=data.description,
            space_id=data.space_id,
            parent_section_id=data.parent_section_id,
            order_index=data.order_index,
        )
        self.db.add(section)
        await self.db.flush()
        await self.db.refresh(section)
        return section

    async def get_sections(self, space_id: int) -> List[Section]:
        result = await self.db.execute(
            select(Section).where(Section.space_id == space_id).order_by(Section.order_index)
        )
        return list(result.scalars().all())

    async def get_section(self, section_id: int) -> Section:
        result = await self.db.execute(select(Section).where(Section.id == section_id))
        section = result.scalar_one_or_none()
        if not section:
            raise HTTPException(status_code=404, detail="Section not found")
        return section

    # --- Pages ---
    async def create_page(self, data: PageCreate, author_id: int) -> Page:
        slug = slugify(data.title)
        # Extract plain text from content for search
        content_plain = self._extract_plain_text(data.content) if data.content else None

        page = Page(
            title=data.title,
            slug=slug,
            content=data.content,
            content_plain=content_plain,
            section_id=data.section_id,
            parent_page_id=data.parent_page_id,
            order_index=data.order_index,
            author_id=author_id,
            last_edited_by_id=author_id,
            sensitivity=data.sensitivity,
        )
        self.db.add(page)
        await self.db.flush()
        await self.db.refresh(page)

        # Create initial version
        version = PageVersion(
            page_id=page.id,
            version_number=1,
            title=page.title,
            content=page.content,
            author_id=author_id,
            change_summary="Initial creation",
        )
        self.db.add(version)
        await self.db.flush()
        return page

    async def get_pages(self, section_id: int) -> List[Page]:
        result = await self.db.execute(
            select(Page).where(Page.section_id == section_id).order_by(Page.title)
        )
        return list(result.scalars().all())

    async def get_page(self, page_id: int) -> Page:
        result = await self.db.execute(select(Page).where(Page.id == page_id))
        page = result.scalar_one_or_none()
        if not page:
            raise HTTPException(status_code=404, detail="Page not found")
        return page

    async def update_page(self, page_id: int, data: PageUpdate, author_id: int) -> Page:
        page = await self.get_page(page_id)

        # Get current max version number
        result = await self.db.execute(
            select(func.max(PageVersion.version_number)).where(PageVersion.page_id == page_id)
        )
        max_version = result.scalar() or 0

        update_data = data.model_dump(exclude_unset=True, exclude={"change_summary"})
        for field, value in update_data.items():
            setattr(page, field, value)

        if data.content is not None:
            page.content_plain = self._extract_plain_text(data.content)

        # Update last editor
        page.last_edited_by_id = author_id

        # Create new version
        version = PageVersion(
            page_id=page.id,
            version_number=max_version + 1,
            title=page.title,
            content=page.content,
            author_id=author_id,
            change_summary=data.change_summary or "Updated",
        )
        self.db.add(version)
        await self.db.flush()
        await self.db.refresh(page)
        return page

    async def get_page_versions(self, page_id: int) -> List[PageVersion]:
        result = await self.db.execute(
            select(PageVersion)
            .where(PageVersion.page_id == page_id)
            .order_by(PageVersion.version_number.desc())
        )
        return list(result.scalars().all())

    async def delete_page(self, page_id: int) -> None:
        page = await self.get_page(page_id)
        await self.db.delete(page)

    def _extract_plain_text(self, content: str) -> str:
        """Extract plain text from content for search indexing.
        In a full implementation this would parse block-based JSON content."""
        if not content:
            return ""
        # For now, return as-is (content is plain text or markdown)
        return content[:10000]
