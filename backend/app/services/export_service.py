"""Export service: generate Confluence-compatible HTML ZIP from NexusOps spaces.

The produced ZIP has the same structure as a Confluence HTML space export:
  SpaceKey/index.html            — space metadata + nested <ul> page tree
  SpaceKey/PageSlug_PageId.html  — each page with breadcrumbs + body
  SpaceKey/attachments/PID/file  — attachment files
  SpaceKey/styles/site.css       — basic CSS
"""
import io
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Space, Section, Page, PageAttachment


UPLOAD_DIR = Path("uploads/attachments")


class ExportService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def export_space_confluence_html(self, space_id: int) -> bytes:
        """Export a space as a Confluence-compatible HTML ZIP."""
        space = await self._get_space(space_id)
        sections = await self._get_sections(space_id)

        buf = io.BytesIO()
        space_key = space.slug or "export"

        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            # Collect all pages for index tree
            all_section_trees: List[Dict] = []

            for section in sections:
                pages = await self._get_pages_for_section(section.id)
                if not pages:
                    continue

                # Build page tree for this section
                root_pages = [p for p in pages if p.parent_page_id is None]
                page_children_map = self._build_children_map(pages)

                section_node = {
                    "title": section.name,
                    "children": [],
                }

                for rp in root_pages:
                    page_tree = self._build_page_tree_node(rp, page_children_map)
                    section_node["children"].append(page_tree)

                    # Write page HTML files recursively
                    await self._write_page_html(
                        zf, space_key, space.name, rp, page_children_map, pages, [],
                    )

                all_section_trees.append(section_node)

            # Write index.html
            index_html = self._render_index_html(space, all_section_trees)
            zf.writestr(f"{space_key}/index.html", index_html)

            # Write CSS
            zf.writestr(f"{space_key}/styles/site.css", _SITE_CSS)

        return buf.getvalue()

    # ── Internal helpers ──

    async def _get_space(self, space_id: int) -> Space:
        result = await self.db.execute(select(Space).where(Space.id == space_id))
        space = result.scalar_one_or_none()
        if not space:
            from fastapi import HTTPException
            raise HTTPException(404, "Space not found")
        return space

    async def _get_sections(self, space_id: int) -> List[Section]:
        result = await self.db.execute(
            select(Section).where(Section.space_id == space_id).order_by(Section.order_index)
        )
        return list(result.scalars().all())

    async def _get_pages_for_section(self, section_id: int) -> List[Page]:
        result = await self.db.execute(
            select(Page).where(Page.section_id == section_id).order_by(Page.order_index)
        )
        return list(result.scalars().all())

    async def _get_page_attachments(self, page_id: int) -> List[PageAttachment]:
        result = await self.db.execute(
            select(PageAttachment).where(PageAttachment.page_id == page_id)
        )
        return list(result.scalars().all())

    def _build_children_map(self, pages: List[Page]) -> Dict[int, List[Page]]:
        """Build a map of parent_page_id → list of child pages."""
        children: Dict[int, List[Page]] = {}
        for p in pages:
            pid = p.parent_page_id
            if pid is not None:
                children.setdefault(pid, []).append(p)
        return children

    def _build_page_tree_node(self, page: Page, children_map: Dict[int, List[Page]]) -> Dict:
        """Recursively build a tree node dict for a page."""
        node = {
            "id": page.id,
            "title": page.title,
            "href": self._page_filename(page),
            "children": [],
        }
        for child in children_map.get(page.id, []):
            node["children"].append(self._build_page_tree_node(child, children_map))
        return node

    def _page_filename(self, page: Page) -> str:
        safe = (page.slug or "page").replace("/", "-")[:80]
        return f"{safe}_{page.id}.html"

    async def _write_page_html(
        self, zf: zipfile.ZipFile, space_key: str, space_name: str,
        page: Page, children_map: Dict[int, List[Page]],
        all_pages: List[Page], breadcrumbs: List[str],
    ):
        """Write a page and its children as HTML files in the ZIP, with attachments."""
        filename = self._page_filename(page)

        # Gather attachments
        attachments = await self._get_page_attachments(page.id)
        body_html = page.content or ""

        # Copy attachment files and rewrite URLs
        for att in attachments:
            att_zip_path = f"{space_key}/attachments/{page.id}/{att.original_filename}"
            file_on_disk = Path(att.file_path)
            if file_on_disk.exists():
                zf.write(str(file_on_disk), att_zip_path)
            else:
                # Try relative to cwd
                alt = Path.cwd() / att.file_path
                if alt.exists():
                    zf.write(str(alt), att_zip_path)

            # Rewrite content URLs: /api/v1/documents/attachments/{id}/download → relative path
            api_url = f"/api/v1/documents/attachments/{att.id}/download"
            relative_att = f"attachments/{page.id}/{att.original_filename}"
            body_html = body_html.replace(api_url, relative_att)

        # Build breadcrumb HTML
        bc_html = ""
        if breadcrumbs:
            bc_items = "".join(f"<li><span>{b}</span></li>" for b in breadcrumbs)
            bc_html = f'<ol id="breadcrumbs"><li class="first"><span><a href="index.html">{space_name}</a></span></li>{bc_items}</ol>'

        page_html = _PAGE_TEMPLATE.format(
            space_name=_esc(space_name),
            page_title=_esc(page.title),
            breadcrumbs=bc_html,
            body=body_html,
            author="NexusOps",
            date=page.created_at.strftime("%b %d, %Y") if page.created_at else "",
            generated=datetime.now(timezone.utc).strftime("%b %d, %Y %H:%M"),
        )
        zf.writestr(f"{space_key}/{filename}", page_html)

        # Recurse children
        new_breadcrumbs = breadcrumbs + [page.title]
        for child in children_map.get(page.id, []):
            await self._write_page_html(
                zf, space_key, space_name, child, children_map, all_pages, new_breadcrumbs,
            )

    def _render_index_html(self, space: Space, section_trees: List[Dict]) -> str:
        """Render index.html with space info and page tree."""
        tree_html = self._render_tree_ul(section_trees)

        return f"""<!DOCTYPE html>
<html>
<head>
    <title>{_esc(space.name)}</title>
    <link rel="stylesheet" href="styles/site.css" type="text/css" />
    <META http-equiv="Content-Type" content="text/html; charset=UTF-8">
</head>
<body class="theme-default aui-theme-default">
    <div id="page">
        <div id="main" class="aui-page-panel">
            <div id="main-header">
                <h1 id="title-heading" class="pagetitle">
                    <span id="title-text">Space Details:</span>
                </h1>
            </div>
            <div id="content">
                <div id="main-content" class="pageSection">
                    <table class="confluenceTable">
                        <tr><th class="confluenceTh">Key</th><td class="confluenceTd">{_esc(space.slug)}</td></tr>
                        <tr><th class="confluenceTh">Name</th><td class="confluenceTd">{_esc(space.name)}</td></tr>
                        <tr><th class="confluenceTh">Description</th><td class="confluenceTd">{_esc(space.description or '')}</td></tr>
                    </table>
                </div>
                <br/><br/>
                <div class="pageSection">
                    <div class="pageSectionHeader">
                        <h2 class="pageSectionTitle">Available Pages:</h2>
                    </div>
                    {tree_html}
                </div>
            </div>
        </div>
        <div id="footer" role="contentinfo">
            <section class="footer-body">
                <p>Document generated by NexusOps on {datetime.now(timezone.utc).strftime("%b %d, %Y %H:%M")}</p>
            </section>
        </div>
    </div>
</body>
</html>"""

    def _render_tree_ul(self, nodes: List[Dict]) -> str:
        """Render a nested <ul> tree from node dicts."""
        if not nodes:
            return ""
        parts = []
        for node in nodes:
            children = node.get("children", [])
            # If node has href, it's a page; if it only has title + children, it's a section header
            if "href" in node:
                link = f'<a href="{_esc(node["href"])}">{_esc(node["title"])}</a>'
            else:
                link = f"<strong>{_esc(node['title'])}</strong>"

            child_html = self._render_tree_ul(children) if children else ""
            parts.append(f"<li>{link}{child_html}</li>")
        return "<ul>" + "".join(parts) + "</ul>"


# ── Constants ──

def _esc(s: str) -> str:
    """HTML-escape a string."""
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


_PAGE_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
    <title>{space_name} : {page_title}</title>
    <link rel="stylesheet" href="styles/site.css" type="text/css" />
    <META http-equiv="Content-Type" content="text/html; charset=UTF-8">
</head>
<body class="theme-default aui-theme-default">
    <div id="page">
        <div id="main" class="aui-page-panel">
            <div id="main-header">
                <div id="breadcrumb-section">{breadcrumbs}</div>
                <h1 id="title-heading" class="pagetitle">
                    <span id="title-text">{space_name} : {page_title}</span>
                </h1>
            </div>
            <div id="content" class="view">
                <div class="page-metadata">
                    Created by <span class='author'> {author}</span> on {date}
                </div>
                <div id="main-content" class="wiki-content group">
                    {body}
                </div>
            </div>
        </div>
        <div id="footer" role="contentinfo">
            <section class="footer-body">
                <p>Document generated by NexusOps on {generated}</p>
            </section>
        </div>
    </div>
</body>
</html>"""

_SITE_CSS = """
/* Confluence-compatible basic styles */
body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin: 0; padding: 0; color: #172b4d; }
.aui-page-panel { max-width: 1200px; margin: 0 auto; padding: 20px; }
.pagetitle { font-size: 24px; color: #172b4d; margin: 0; }
.page-metadata { color: #6b778c; font-size: 12px; margin: 10px 0 20px; }
.wiki-content { line-height: 1.6; }
.wiki-content h1 { font-size: 24px; }
.wiki-content h2 { font-size: 20px; }
.wiki-content h3 { font-size: 16px; }
.wiki-content table { border-collapse: collapse; width: 100%; margin: 16px 0; }
.wiki-content th, .wiki-content td { border: 1px solid #dfe1e5; padding: 8px 12px; text-align: left; }
.wiki-content th { background: #f4f5f7; font-weight: 600; }
.wiki-content img { max-width: 100%; height: auto; }
.wiki-content pre { background: #f4f5f7; padding: 12px; border-radius: 3px; overflow-x: auto; }
.wiki-content code { background: #f4f5f7; padding: 2px 4px; border-radius: 3px; font-size: 0.9em; }
.confluenceTable { border-collapse: collapse; }
.confluenceTable th, .confluenceTable td { border: 1px solid #dfe1e5; padding: 7px 10px; }
.confluenceTable th { background: #f4f5f7; }
#breadcrumbs { list-style: none; padding: 0; margin: 0 0 8px; display: flex; gap: 4px; font-size: 12px; color: #6b778c; }
#breadcrumbs li::after { content: ' > '; margin: 0 4px; }
#breadcrumbs li:last-child::after { content: ''; }
#breadcrumbs a { color: #0052cc; text-decoration: none; }
#footer { margin-top: 40px; padding: 20px 0; border-top: 1px solid #dfe1e5; color: #6b778c; font-size: 12px; }
ul { padding-left: 20px; }
"""
