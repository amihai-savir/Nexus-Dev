import hashlib
import re
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from fastapi import HTTPException, status
from typing import List, Optional
from slugify import slugify
from app.models.document import Space, Section, Page, PageVersion
from app.schemas.document import (
    SpaceCreate, SpaceUpdate, SectionCreate, PageCreate, PageUpdate,
)
from app.services.ai_service import AIService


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
        # Strip HTML tags for plain text
        text = re.sub(r'<[^>]+>', ' ', content)
        text = re.sub(r'\s+', ' ', text).strip()
        return text[:10000]

    # --- Section / Space AI Summary ---

    def _compute_pages_hash(self, pages: List[Page]) -> str:
        """Hash of page ids + updated_at to detect changes."""
        parts = sorted(f"{p.id}:{p.updated_at.isoformat() if p.updated_at else ''}" for p in pages)
        return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]

    async def _collect_section_pages(self, section_id: int) -> List[Page]:
        """Get all pages in a section (including sub-pages)."""
        result = await self.db.execute(
            select(Page).where(Page.section_id == section_id).order_by(Page.order_index)
        )
        return list(result.scalars().all())

    async def _collect_space_pages(self, space_id: int) -> List[Page]:
        """Get all pages across all sections in a space."""
        sections = await self.get_sections(space_id)
        all_pages: List[Page] = []
        for section in sections:
            pages = await self._collect_section_pages(section.id)
            all_pages.extend(pages)
        return all_pages

    async def get_section_summary(self, section_id: int) -> dict:
        """Get or generate executive summary + TOC for a section.
        
        Only regenerates when pages have changed (hash mismatch).
        Returns dict with: name, ai_summary, ai_summary_updated_at, pages_count, toc.
        """
        section = await self.get_section(section_id)
        pages = await self._collect_section_pages(section_id)
        current_hash = self._compute_pages_hash(pages)

        # Build TOC (always fresh)
        toc = [{"id": p.id, "title": p.title, "updated_at": p.updated_at.isoformat() if p.updated_at else None}
               for p in pages]

        # Check if cached summary is still valid
        if section.ai_summary and section.pages_hash == current_hash:
            return {
                "name": section.name,
                "ai_summary": section.ai_summary,
                "ai_summary_updated_at": section.ai_summary_updated_at.isoformat() if section.ai_summary_updated_at else None,
                "pages_count": len(pages),
                "toc": toc,
                "cached": True,
            }

        # Generate new summary
        ai_summary = await self._generate_summary(section.name, pages)
        section.ai_summary = ai_summary
        section.ai_summary_updated_at = datetime.now(timezone.utc)
        section.pages_hash = current_hash
        await self.db.flush()
        await self.db.refresh(section)

        return {
            "name": section.name,
            "ai_summary": ai_summary,
            "ai_summary_updated_at": section.ai_summary_updated_at.isoformat() if section.ai_summary_updated_at else None,
            "pages_count": len(pages),
            "toc": toc,
            "cached": False,
        }

    async def get_space_summary(self, space_id: int) -> dict:
        """Get or generate executive summary + TOC for a space."""
        space = await self.get_space(space_id)
        all_pages = await self._collect_space_pages(space_id)
        current_hash = self._compute_pages_hash(all_pages)
        sections = await self.get_sections(space_id)

        # Build TOC grouped by section
        toc_sections = []
        for sec in sections:
            sec_pages = [p for p in all_pages if p.section_id == sec.id]
            toc_sections.append({
                "section_id": sec.id,
                "section_name": sec.name,
                "pages": [{"id": p.id, "title": p.title, "updated_at": p.updated_at.isoformat() if p.updated_at else None}
                          for p in sec_pages],
            })

        if space.ai_summary and space.pages_hash == current_hash:
            return {
                "name": space.name,
                "ai_summary": space.ai_summary,
                "ai_summary_updated_at": space.ai_summary_updated_at.isoformat() if space.ai_summary_updated_at else None,
                "pages_count": len(all_pages),
                "sections_count": len(sections),
                "toc": toc_sections,
                "cached": True,
            }

        ai_summary = await self._generate_summary(space.name, all_pages)
        space.ai_summary = ai_summary
        space.ai_summary_updated_at = datetime.now(timezone.utc)
        space.pages_hash = current_hash
        await self.db.flush()
        await self.db.refresh(space)

        return {
            "name": space.name,
            "ai_summary": ai_summary,
            "ai_summary_updated_at": space.ai_summary_updated_at.isoformat() if space.ai_summary_updated_at else None,
            "pages_count": len(all_pages),
            "sections_count": len(sections),
            "toc": toc_sections,
            "cached": False,
        }

    async def _generate_summary(self, container_name: str, pages: List[Page]) -> str:
        """Generate executive summary using AI based on page titles and content snippets."""
        if not pages:
            return f"No pages in **{container_name}** yet."

        # Build page digest for the LLM prompt
        digest_parts = []
        for p in pages[:30]:  # Cap at 30 pages
            plain = self._extract_plain_text(p.content or "")[:500]
            digest_parts.append(f"- **{p.title}**: {plain}")
        digest = "\n".join(digest_parts)

        ai = AIService()
        system = """You are a technical writer creating an executive summary for a documentation section.
Write a concise executive summary (3-5 sentences) that captures the key themes and purpose.
Then add a brief table of contents with one-line descriptions per page.
Format as HTML with <h3>Executive Summary</h3> and <h3>Contents</h3> sections.
Keep it professional and informative."""

        user_prompt = f'Section: "{container_name}"\n\nPages:\n{digest}'
        return await ai.generate_content(user_prompt, context=system)
