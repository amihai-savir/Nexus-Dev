"""Import service for Confluence and Jira data.

Supported formats:
  - Confluence: XML export (entities.xml inside the space export ZIP)
                or HTML export ZIP (space → folders → .html files)
  - Jira:       CSV export (from Jira's built-in issue export)
                or JSON export (from Jira REST API /rest/api/2/search)
"""
import csv
import io
import json
import re
import zipfile
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional
from xml.etree import ElementTree

from fastapi import HTTPException
from slugify import slugify
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Space, Section, Page, PageVersion
from app.models.work_item import (
    WorkItem, Board, Sprint,
    WorkItemType, WorkItemStatus, WorkItemPriority,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class _HTMLTextExtractor(HTMLParser):
    """Strip HTML tags, keep text."""
    def __init__(self):
        super().__init__()
        self._parts: list[str] = []

    def handle_data(self, data: str):
        self._parts.append(data)

    def get_text(self) -> str:
        return " ".join(self._parts)


def _html_to_text(html: str) -> str:
    extractor = _HTMLTextExtractor()
    extractor.feed(html or "")
    return extractor.get_text().strip()


def _parse_datetime(value: Optional[str]) -> Optional[datetime]:
    """Best-effort ISO / Jira datetime parsing."""
    if not value:
        return None
    for fmt in (
        "%Y-%m-%dT%H:%M:%S.%f%z",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S",
        "%d/%b/%y %I:%M %p",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
    ):
        try:
            return datetime.strptime(value.strip(), fmt)
        except (ValueError, AttributeError):
            continue
    return None


_JIRA_TYPE_MAP: Dict[str, WorkItemType] = {
    "initiative": WorkItemType.INITIATIVE,
    "epic": WorkItemType.EPIC,
    "feature": WorkItemType.FEATURE,
    "story": WorkItemType.STORY,
    "task": WorkItemType.STORY,
    "sub-task": WorkItemType.SUBTASK,
    "subtask": WorkItemType.SUBTASK,
    "bug": WorkItemType.BUG,
    "improvement": WorkItemType.STORY,
    "new feature": WorkItemType.FEATURE,
}

_JIRA_STATUS_MAP: Dict[str, WorkItemStatus] = {
    "open": WorkItemStatus.TODO,
    "to do": WorkItemStatus.TODO,
    "in progress": WorkItemStatus.IN_PROGRESS,
    "in review": WorkItemStatus.IN_REVIEW,
    "code review": WorkItemStatus.IN_REVIEW,
    "testing": WorkItemStatus.TESTING,
    "qa": WorkItemStatus.TESTING,
    "done": WorkItemStatus.DONE,
    "resolved": WorkItemStatus.DONE,
    "closed": WorkItemStatus.DONE,
    "blocked": WorkItemStatus.BLOCKED,
    "cancelled": WorkItemStatus.CANCELLED,
    "reopened": WorkItemStatus.TODO,
    "backlog": WorkItemStatus.BACKLOG,
}

_JIRA_PRIORITY_MAP: Dict[str, WorkItemPriority] = {
    "blocker": WorkItemPriority.CRITICAL,
    "critical": WorkItemPriority.CRITICAL,
    "highest": WorkItemPriority.CRITICAL,
    "high": WorkItemPriority.HIGH,
    "major": WorkItemPriority.HIGH,
    "medium": WorkItemPriority.MEDIUM,
    "normal": WorkItemPriority.MEDIUM,
    "low": WorkItemPriority.LOW,
    "minor": WorkItemPriority.LOW,
    "lowest": WorkItemPriority.LOW,
    "trivial": WorkItemPriority.LOW,
}


# ---------------------------------------------------------------------------
# Import Service
# ---------------------------------------------------------------------------

class ImportService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ===================================================================
    # CONFLUENCE IMPORT
    # ===================================================================
    async def import_confluence(
        self, file_bytes: bytes, filename: str, owner_id: int,
    ) -> Dict[str, Any]:
        """Import a Confluence export file (XML or HTML ZIP)."""
        if filename.endswith(".xml"):
            return await self._import_confluence_xml(file_bytes, owner_id)
        elif filename.endswith(".zip"):
            return await self._import_confluence_zip(file_bytes, owner_id)
        else:
            raise HTTPException(400, "Unsupported Confluence export format. Provide .xml or .zip")

    # ---------- Confluence XML (entities.xml) ----------
    async def _import_confluence_xml(
        self, xml_bytes: bytes, owner_id: int,
    ) -> Dict[str, Any]:
        stats = {"spaces": 0, "sections": 0, "pages": 0, "skipped": 0}
        try:
            root = ElementTree.fromstring(xml_bytes)
        except ElementTree.ParseError as e:
            raise HTTPException(400, f"Invalid XML: {e}")

        # Confluence XML uses <object class="Space|Page|...">
        space_map: Dict[str, int] = {}   # confluence-space-key → nexusops space id
        page_parent_map: Dict[str, str] = {}  # page-id → parent-page-id

        # Pass 1: Spaces
        for obj in root.iter("object"):
            cls = obj.get("class", "")
            if "Space" not in cls:
                continue
            props = self._xml_props(obj)
            name = props.get("name") or props.get("key") or "Imported Space"
            key = props.get("key", "")
            space = await self._get_or_create_space(name, owner_id)
            space_map[key] = space.id
            stats["spaces"] += 1

        # Pass 2: Pages (Confluence pages are flat with parent references)
        page_id_map: Dict[str, int] = {}  # confluence id → nexusops section/page id
        default_space_id = None

        for obj in root.iter("object"):
            cls = obj.get("class", "")
            if "Page" not in cls:
                continue
            props = self._xml_props(obj)
            conf_id = props.get("id", obj.get("id", ""))
            title = props.get("title", "Untitled")
            body = props.get("body") or props.get("bodyAsString") or ""
            space_key = props.get("spaceKey") or props.get("space", "")
            parent_id = props.get("parent", "")

            # Resolve space
            nexus_space_id = space_map.get(space_key)
            if not nexus_space_id:
                if not default_space_id:
                    sp = await self._get_or_create_space("Confluence Import", owner_id)
                    default_space_id = sp.id
                nexus_space_id = default_space_id

            # Create as section (for top-level) or page
            content_text = _html_to_text(body)
            if not parent_id:
                # Top-level page → becomes a section with a page inside
                section = await self._create_section(title, nexus_space_id)
                page = await self._create_page(title, body, content_text, section.id, owner_id)
                page_id_map[conf_id] = section.id
                stats["sections"] += 1
                stats["pages"] += 1
            else:
                # Child page — find parent section
                parent_section_id = page_id_map.get(parent_id)
                if not parent_section_id:
                    section = await self._create_section("Imported", nexus_space_id)
                    parent_section_id = section.id
                    stats["sections"] += 1
                page = await self._create_page(title, body, content_text, parent_section_id, owner_id)
                page_id_map[conf_id] = parent_section_id
                stats["pages"] += 1

        await self.db.flush()
        return {"source": "confluence_xml", "stats": stats}

    # ---------- Confluence HTML ZIP ----------
    async def _import_confluence_zip(
        self, zip_bytes: bytes, owner_id: int,
    ) -> Dict[str, Any]:
        stats = {"spaces": 0, "sections": 0, "pages": 0, "skipped": 0}
        try:
            zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
        except zipfile.BadZipFile:
            raise HTTPException(400, "Invalid ZIP file")

        # Check if this contains entities.xml (Confluence XML export bundled in ZIP)
        if "entities.xml" in zf.namelist():
            xml_data = zf.read("entities.xml")
            return await self._import_confluence_xml(xml_data, owner_id)

        # Otherwise treat as HTML export: folder structure = Space / Section / Page.html
        # Typical layout: SpaceName/index.html, SpaceName/PageTitle.html, SpaceName/SubFolder/...
        html_files = sorted([
            n for n in zf.namelist()
            if n.endswith((".html", ".htm")) and not n.startswith("__MACOSX")
        ])

        if not html_files:
            raise HTTPException(400, "ZIP contains no HTML files")

        space_cache: Dict[str, int] = {}
        section_cache: Dict[str, int] = {}

        for path in html_files:
            parts = path.replace("\\", "/").split("/")
            # Skip index files
            fname = parts[-1]
            if fname.lower() in ("index.html", "index.htm"):
                continue

            space_name = parts[0] if len(parts) > 1 else "Confluence Import"
            section_name = parts[1] if len(parts) > 2 else "General"
            page_title = re.sub(r"\.html?$", "", fname, flags=re.IGNORECASE).replace("-", " ").replace("_", " ")

            # Get or create space
            if space_name not in space_cache:
                sp = await self._get_or_create_space(space_name, owner_id)
                space_cache[space_name] = sp.id
                stats["spaces"] += 1

            # Get or create section
            sec_key = f"{space_name}/{section_name}"
            if sec_key not in section_cache:
                sec = await self._create_section(section_name, space_cache[space_name])
                section_cache[sec_key] = sec.id
                stats["sections"] += 1

            # Read content
            try:
                html_content = zf.read(path).decode("utf-8", errors="replace")
            except Exception:
                stats["skipped"] += 1
                continue

            content_text = _html_to_text(html_content)
            await self._create_page(page_title, html_content, content_text, section_cache[sec_key], owner_id)
            stats["pages"] += 1

        await self.db.flush()
        return {"source": "confluence_html_zip", "stats": stats}

    # ===================================================================
    # JIRA IMPORT
    # ===================================================================
    async def import_jira(
        self, file_bytes: bytes, filename: str, owner_id: int, project_key: str = "IMP",
    ) -> Dict[str, Any]:
        """Import a Jira export file (CSV or JSON)."""
        if filename.endswith(".csv"):
            return await self._import_jira_csv(file_bytes, owner_id, project_key)
        elif filename.endswith(".json"):
            return await self._import_jira_json(file_bytes, owner_id, project_key)
        else:
            raise HTTPException(400, "Unsupported Jira export format. Provide .csv or .json")

    # ---------- Jira CSV ----------
    async def _import_jira_csv(
        self, csv_bytes: bytes, owner_id: int, project_key: str,
    ) -> Dict[str, Any]:
        stats = {"work_items": 0, "boards": 0, "sprints": 0, "skipped": 0, "epics": 0}
        text = csv_bytes.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))

        # Normalise header names (Jira exports vary)
        if reader.fieldnames is None:
            raise HTTPException(400, "CSV has no header row")

        board = await self._get_or_create_board(f"{project_key} Board", project_key, owner_id)
        stats["boards"] = 1

        sprint_cache: Dict[str, int] = {}
        epic_key_map: Dict[str, int] = {}  # Jira key → nexusops id

        rows = list(reader)

        # First pass: epics
        for row in rows:
            norm = self._normalise_csv_row(row)
            jira_type = (norm.get("issue_type") or norm.get("type") or "story").lower().strip()
            if jira_type == "epic":
                item = await self._create_work_item_from_jira(norm, owner_id, project_key, board.id, None, sprint_cache, stats)
                if item:
                    jira_key = norm.get("issue_key") or norm.get("key") or ""
                    epic_key_map[jira_key] = item.id
                    stats["epics"] += 1

        # Second pass: everything else
        for row in rows:
            norm = self._normalise_csv_row(row)
            jira_type = (norm.get("issue_type") or norm.get("type") or "story").lower().strip()
            if jira_type == "epic":
                continue  # already imported

            epic_link_key = norm.get("epic_link") or norm.get("epic") or ""
            parent_id = epic_key_map.get(epic_link_key)

            await self._create_work_item_from_jira(norm, owner_id, project_key, board.id, parent_id, sprint_cache, stats)

        await self.db.flush()
        return {"source": "jira_csv", "stats": stats}

    # ---------- Jira JSON (REST API search result) ----------
    async def _import_jira_json(
        self, json_bytes: bytes, owner_id: int, project_key: str,
    ) -> Dict[str, Any]:
        stats = {"work_items": 0, "boards": 0, "sprints": 0, "skipped": 0, "epics": 0}
        try:
            data = json.loads(json_bytes)
        except json.JSONDecodeError as e:
            raise HTTPException(400, f"Invalid JSON: {e}")

        issues = data.get("issues", data if isinstance(data, list) else [])
        if not issues:
            raise HTTPException(400, "No issues found in JSON")

        board = await self._get_or_create_board(f"{project_key} Board", project_key, owner_id)
        stats["boards"] = 1

        sprint_cache: Dict[str, int] = {}
        epic_key_map: Dict[str, int] = {}

        # First pass: epics
        for issue in issues:
            fields = issue.get("fields", issue)
            jira_type = self._extract_jira_field(fields, "issuetype", "name", "story").lower()
            if jira_type == "epic":
                item = await self._create_work_item_from_jira_json(issue, owner_id, project_key, board.id, None, sprint_cache, stats)
                if item:
                    epic_key_map[issue.get("key", "")] = item.id
                    stats["epics"] += 1

        # Second pass: non-epics
        for issue in issues:
            fields = issue.get("fields", issue)
            jira_type = self._extract_jira_field(fields, "issuetype", "name", "story").lower()
            if jira_type == "epic":
                continue

            epic_key = self._extract_jira_field(fields, "epic", "key", "")
            if not epic_key:
                epic_key = fields.get("customfield_10014", "")  # Epic Link custom field
            parent_id = epic_key_map.get(epic_key)

            await self._create_work_item_from_jira_json(issue, owner_id, project_key, board.id, parent_id, sprint_cache, stats)

        await self.db.flush()
        return {"source": "jira_json", "stats": stats}

    # ===================================================================
    # Internal helpers
    # ===================================================================

    def _xml_props(self, obj_elem) -> Dict[str, str]:
        """Extract <property name="...">value</property> from Confluence XML object."""
        props = {}
        for prop in obj_elem.iter("property"):
            name = prop.get("name", "")
            props[name] = (prop.text or "").strip()
            # Nested id elements
            for child in prop:
                if child.tag == "id":
                    props[name] = (child.text or "").strip()
        # Also check <id> at object level
        id_elem = obj_elem.find("id")
        if id_elem is not None:
            props["id"] = (id_elem.text or "").strip()
        return props

    async def _get_or_create_space(self, name: str, owner_id: int) -> Space:
        slug = slugify(name)
        result = await self.db.execute(select(Space).where(Space.slug == slug))
        space = result.scalar_one_or_none()
        if space:
            return space
        space = Space(name=name, slug=slug, owner_id=owner_id)
        self.db.add(space)
        await self.db.flush()
        await self.db.refresh(space)
        return space

    async def _create_section(self, name: str, space_id: int) -> Section:
        section = Section(name=name, slug=slugify(name), space_id=space_id)
        self.db.add(section)
        await self.db.flush()
        await self.db.refresh(section)
        return section

    async def _create_page(
        self, title: str, content: str, content_plain: str, section_id: int, author_id: int,
    ) -> Page:
        page = Page(
            title=title,
            slug=slugify(title),
            content=content,
            content_plain=content_plain[:10000] if content_plain else "",
            section_id=section_id,
            author_id=author_id,
        )
        self.db.add(page)
        await self.db.flush()
        await self.db.refresh(page)
        # Initial version
        version = PageVersion(
            page_id=page.id, version_number=1,
            title=title, content=content, author_id=author_id,
            change_summary="Imported from Confluence",
        )
        self.db.add(version)
        await self.db.flush()
        return page

    async def _get_or_create_board(self, name: str, project_key: str, owner_id: int) -> Board:
        result = await self.db.execute(
            select(Board).where(Board.project_key == project_key).limit(1)
        )
        board = result.scalar_one_or_none()
        if board:
            return board
        board = Board(name=name, project_key=project_key, owner_id=owner_id)
        self.db.add(board)
        await self.db.flush()
        await self.db.refresh(board)
        return board

    async def _get_or_create_sprint(
        self, sprint_name: str, board_id: int, cache: Dict[str, int],
    ) -> Optional[int]:
        if not sprint_name:
            return None
        if sprint_name in cache:
            return cache[sprint_name]
        sprint = Sprint(name=sprint_name, board_id=board_id)
        self.db.add(sprint)
        await self.db.flush()
        await self.db.refresh(sprint)
        cache[sprint_name] = sprint.id
        return sprint.id

    async def _generate_key(self, project_key: str) -> str:
        result = await self.db.execute(
            select(func.count(WorkItem.id)).where(WorkItem.project_key == project_key)
        )
        count = result.scalar() or 0
        return f"{project_key}-{count + 1}"

    def _normalise_csv_row(self, row: Dict[str, str]) -> Dict[str, str]:
        """Normalise Jira CSV column names to consistent keys."""
        norm: Dict[str, str] = {}
        mapping = {
            "summary": "title",
            "description": "description",
            "issue key": "issue_key",
            "issue id": "issue_id",
            "issue type": "issue_type",
            "type": "issue_type",
            "status": "status",
            "priority": "priority",
            "resolution": "resolution",
            "assignee": "assignee",
            "reporter": "reporter",
            "created": "created",
            "updated": "updated",
            "resolved": "resolved",
            "due date": "due_date",
            "story points": "story_points",
            "sprint": "sprint",
            "epic link": "epic_link",
            "epic name": "epic_name",
            "labels": "labels",
            "components": "components",
            "fix version/s": "fix_versions",
            "fix versions": "fix_versions",
            "project key": "project_key",
            "project name": "project_name",
            "parent id": "parent_id",
            "original estimate": "original_estimate",
            "time spent": "time_spent",
            "custom field (story points)": "story_points",
        }
        for k, v in row.items():
            key_lower = k.strip().lower()
            norm_key = mapping.get(key_lower, key_lower.replace(" ", "_"))
            norm[norm_key] = v.strip() if v else ""
        return norm

    async def _create_work_item_from_jira(
        self, norm: Dict[str, str], owner_id: int, project_key: str,
        board_id: int, parent_id: Optional[int],
        sprint_cache: Dict[str, int], stats: Dict[str, int],
    ) -> Optional[WorkItem]:
        title = norm.get("title") or norm.get("summary") or ""
        if not title:
            stats["skipped"] += 1
            return None

        jira_type = (norm.get("issue_type") or "story").lower().strip()
        item_type = _JIRA_TYPE_MAP.get(jira_type, WorkItemType.STORY)

        jira_status = (norm.get("status") or "backlog").lower().strip()
        item_status = _JIRA_STATUS_MAP.get(jira_status, WorkItemStatus.BACKLOG)

        jira_priority = (norm.get("priority") or "medium").lower().strip()
        item_priority = _JIRA_PRIORITY_MAP.get(jira_priority, WorkItemPriority.MEDIUM)

        story_pts = None
        sp_raw = norm.get("story_points", "")
        if sp_raw:
            try:
                story_pts = int(float(sp_raw))
            except ValueError:
                pass

        sprint_name = norm.get("sprint", "")
        prev_cache_len = len(sprint_cache)
        sprint_id = await self._get_or_create_sprint(sprint_name, board_id, sprint_cache)
        if len(sprint_cache) > prev_cache_len:
            stats["sprints"] += 1

        labels_raw = norm.get("labels", "")
        labels = [l.strip() for l in labels_raw.split(",") if l.strip()] if labels_raw else None

        key = await self._generate_key(project_key)

        # Preserve original Jira data as custom_fields
        custom_fields = {
            "jira_key": norm.get("issue_key") or norm.get("key") or "",
            "jira_status": norm.get("status", ""),
            "jira_assignee": norm.get("assignee", ""),
            "jira_reporter": norm.get("reporter", ""),
            "jira_created": norm.get("created", ""),
            "jira_updated": norm.get("updated", ""),
            "jira_resolved": norm.get("resolved", ""),
            "jira_components": norm.get("components", ""),
            "jira_fix_versions": norm.get("fix_versions", ""),
        }
        # Remove empty values
        custom_fields = {k: v for k, v in custom_fields.items() if v}

        resolved_at = _parse_datetime(norm.get("resolved"))
        created_at = _parse_datetime(norm.get("created")) or datetime.now(timezone.utc)
        updated_at = _parse_datetime(norm.get("updated")) or datetime.now(timezone.utc)

        item = WorkItem(
            key=key,
            title=title[:500],
            description=norm.get("description", "")[:50000] or None,
            item_type=item_type,
            status=item_status,
            priority=item_priority,
            story_points=story_pts,
            reporter_id=owner_id,
            parent_id=parent_id,
            sprint_id=sprint_id,
            board_id=board_id,
            project_key=project_key,
            labels=labels,
            custom_fields=custom_fields,
            created_at=created_at,
            updated_at=updated_at,
            resolved_at=resolved_at,
        )
        self.db.add(item)
        await self.db.flush()
        await self.db.refresh(item)
        stats["work_items"] += 1
        return item

    def _extract_jira_field(
        self, fields: dict, key: str, subkey: str, default: str = "",
    ) -> str:
        """Safely extract nested Jira field like fields.issuetype.name."""
        val = fields.get(key)
        if isinstance(val, dict):
            return val.get(subkey, default)
        if isinstance(val, str):
            return val
        return default

    async def _create_work_item_from_jira_json(
        self, issue: dict, owner_id: int, project_key: str,
        board_id: int, parent_id: Optional[int],
        sprint_cache: Dict[str, int], stats: Dict[str, int],
    ) -> Optional[WorkItem]:
        fields = issue.get("fields", issue)
        title = fields.get("summary") or "Untitled"
        description = fields.get("description") or ""
        if isinstance(description, dict):
            # Jira Cloud ADF format — extract text nodes
            description = json.dumps(description)

        jira_type = self._extract_jira_field(fields, "issuetype", "name", "story").lower()
        item_type = _JIRA_TYPE_MAP.get(jira_type, WorkItemType.STORY)

        jira_status = self._extract_jira_field(fields, "status", "name", "backlog").lower()
        item_status = _JIRA_STATUS_MAP.get(jira_status, WorkItemStatus.BACKLOG)

        jira_priority = self._extract_jira_field(fields, "priority", "name", "medium").lower()
        item_priority = _JIRA_PRIORITY_MAP.get(jira_priority, WorkItemPriority.MEDIUM)

        story_pts = fields.get("story_points") or fields.get("customfield_10028")
        if story_pts:
            try:
                story_pts = int(float(story_pts))
            except (ValueError, TypeError):
                story_pts = None

        # Sprint
        sprint_data = fields.get("sprint") or {}
        sprint_name = sprint_data.get("name", "") if isinstance(sprint_data, dict) else ""
        sprint_id = await self._get_or_create_sprint(sprint_name, board_id, sprint_cache)

        labels = fields.get("labels") or None

        key = await self._generate_key(project_key)

        custom_fields = {
            "jira_key": issue.get("key", ""),
            "jira_id": str(issue.get("id", "")),
            "jira_status": self._extract_jira_field(fields, "status", "name", ""),
            "jira_assignee": self._extract_jira_field(fields, "assignee", "displayName", ""),
            "jira_reporter": self._extract_jira_field(fields, "reporter", "displayName", ""),
            "jira_created": fields.get("created", ""),
            "jira_updated": fields.get("updated", ""),
            "jira_resolved": fields.get("resolutiondate", ""),
            "jira_components": ", ".join(c.get("name", "") for c in (fields.get("components") or [])),
            "jira_fix_versions": ", ".join(v.get("name", "") for v in (fields.get("fixVersions") or [])),
        }
        custom_fields = {k: v for k, v in custom_fields.items() if v}

        resolved_at = _parse_datetime(fields.get("resolutiondate"))
        created_at = _parse_datetime(fields.get("created")) or datetime.now(timezone.utc)
        updated_at = _parse_datetime(fields.get("updated")) or datetime.now(timezone.utc)

        item = WorkItem(
            key=key,
            title=title[:500],
            description=description[:50000] or None,
            item_type=item_type,
            status=item_status,
            priority=item_priority,
            story_points=story_pts,
            reporter_id=owner_id,
            parent_id=parent_id,
            sprint_id=sprint_id,
            board_id=board_id,
            project_key=project_key,
            labels=labels,
            custom_fields=custom_fields,
            created_at=created_at,
            updated_at=updated_at,
            resolved_at=resolved_at,
        )
        self.db.add(item)
        await self.db.flush()
        await self.db.refresh(item)
        stats["work_items"] += 1
        return item
