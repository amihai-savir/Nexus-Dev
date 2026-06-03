"""Confluence Cloud REST API client for live integration.

Uses Atlassian Cloud REST API v2 (wiki/api/v2) with email + API token auth.
Docs: https://developer.atlassian.com/cloud/confluence/rest/v2/
"""
import logging
from typing import List, Dict, Optional, Any
from datetime import datetime, timezone

import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.models.integration import (
    IntegrationToken, IntegrationType, SyncedConfluencePage, SyncStatus,
)
from app.models.document import Space, Section, Page
from app.core.encryption import decrypt_token
from slugify import slugify

logger = logging.getLogger("nexusops.confluence")

# Timeout for Confluence API calls
_TIMEOUT = httpx.Timeout(30.0, connect=10.0)


class ConfluenceService:
    """Live Confluence Cloud integration."""

    def __init__(self, db: AsyncSession, user_id: int):
        self.db = db
        self.user_id = user_id
        self._client: Optional[httpx.AsyncClient] = None

    # ── bootstrap ─────────────────────────────────────────────────

    async def _get_token(self) -> IntegrationToken:
        result = await self.db.execute(
            select(IntegrationToken).where(
                and_(
                    IntegrationToken.user_id == self.user_id,
                    IntegrationToken.integration_type == IntegrationType.CONFLUENCE,
                )
            )
        )
        token = result.scalar_one_or_none()
        if not token:
            raise ValueError("No Confluence integration configured. Add your token in Settings → Integrations.")
        return token

    async def _client_for(self, token: IntegrationToken) -> httpx.AsyncClient:
        """Build an authenticated httpx client for Confluence Cloud."""
        if self._client:
            return self._client
        base_url = (token.base_url or "").rstrip("/")
        if not base_url:
            raise ValueError("Confluence base URL is not configured.")
        api_token = decrypt_token(token.encrypted_token)
        username = token.username or ""
        self._client = httpx.AsyncClient(
            base_url=base_url,
            auth=(username, api_token),
            timeout=_TIMEOUT,
            headers={"Accept": "application/json"},
        )
        return self._client

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None

    # ── test connection ───────────────────────────────────────────

    async def test_connection(self) -> Dict[str, Any]:
        """Verify the stored credentials work by fetching current user info."""
        token = await self._get_token()
        client = await self._client_for(token)
        try:
            resp = await client.get("/wiki/rest/api/user/current")
            resp.raise_for_status()
            data = resp.json()
            return {
                "success": True,
                "user": data.get("displayName", data.get("username", "unknown")),
                "base_url": token.base_url,
            }
        except httpx.HTTPStatusError as e:
            return {"success": False, "error": f"HTTP {e.response.status_code}: {e.response.text[:200]}"}
        except Exception as e:
            return {"success": False, "error": str(e)}
        finally:
            await self.close()

    # ── read from Confluence ──────────────────────────────────────

    async def list_spaces(self) -> List[Dict]:
        """List all Confluence spaces the user has access to."""
        token = await self._get_token()
        client = await self._client_for(token)
        try:
            spaces = []
            url = "/wiki/api/v2/spaces?limit=50"
            while url:
                resp = await client.get(url)
                resp.raise_for_status()
                data = resp.json()
                for s in data.get("results", []):
                    spaces.append({
                        "id": s["id"],
                        "key": s.get("key", ""),
                        "name": s.get("name", ""),
                        "type": s.get("type", "global"),
                        "status": s.get("status", "current"),
                    })
                # Pagination
                next_link = data.get("_links", {}).get("next")
                url = next_link if next_link else None
            return spaces
        finally:
            await self.close()

    async def list_pages(self, space_key: str, limit: int = 50) -> List[Dict]:
        """List pages in a Confluence space."""
        token = await self._get_token()
        client = await self._client_for(token)
        try:
            # Use v1 CQL search for better space filtering
            params = {
                "cql": f'space="{space_key}" AND type=page ORDER BY lastModified DESC',
                "limit": limit,
                "expand": "version,history.lastUpdated",
            }
            resp = await client.get("/wiki/rest/api/content/search", params=params)
            resp.raise_for_status()
            data = resp.json()
            pages = []
            for p in data.get("results", []):
                version = p.get("version", {})
                pages.append({
                    "id": p["id"],
                    "title": p.get("title", ""),
                    "status": p.get("status", "current"),
                    "version": version.get("number", 1),
                    "last_updated": version.get("when", ""),
                    "last_updated_by": version.get("by", {}).get("displayName", ""),
                })
            return pages
        finally:
            await self.close()

    async def get_page_content(self, page_id: str) -> Dict:
        """Fetch a single page's full content (storage format)."""
        token = await self._get_token()
        client = await self._client_for(token)
        try:
            resp = await client.get(
                f"/wiki/rest/api/content/{page_id}",
                params={"expand": "body.storage,version,space"},
            )
            resp.raise_for_status()
            data = resp.json()
            return {
                "id": data["id"],
                "title": data.get("title", ""),
                "space_key": data.get("space", {}).get("key", ""),
                "version": data.get("version", {}).get("number", 1),
                "content": data.get("body", {}).get("storage", {}).get("value", ""),
                "last_updated": data.get("version", {}).get("when", ""),
            }
        finally:
            await self.close()

    async def get_recent_updates(self, limit: int = 20) -> List[Dict]:
        """Fetch recently updated content across all spaces."""
        token = await self._get_token()
        client = await self._client_for(token)
        try:
            params = {
                "cql": "type=page ORDER BY lastModified DESC",
                "limit": limit,
                "expand": "version,space",
            }
            resp = await client.get("/wiki/rest/api/content/search", params=params)
            resp.raise_for_status()
            data = resp.json()
            items = []
            for p in data.get("results", []):
                version = p.get("version", {})
                items.append({
                    "id": p["id"],
                    "title": p.get("title", ""),
                    "space_key": p.get("space", {}).get("key", ""),
                    "space_name": p.get("space", {}).get("name", ""),
                    "version": version.get("number", 1),
                    "last_updated": version.get("when", ""),
                    "updated_by": version.get("by", {}).get("displayName", ""),
                    "type": "confluence_page",
                })
            return items
        finally:
            await self.close()

    # ── sync: pull Confluence → NexusOps wiki ─────────────────────

    async def sync_page_to_wiki(self, confluence_page_id: str) -> Dict:
        """Pull a single Confluence page into NexusOps as a wiki page."""
        page_data = await self.get_page_content(confluence_page_id)

        # Find or create the NexusOps space matching the Confluence space
        space_key = page_data["space_key"]
        result = await self.db.execute(
            select(Space).where(Space.name == f"Confluence: {space_key}")
        )
        space = result.scalar_one_or_none()
        if not space:
            sname = f"Confluence: {space_key}"
            space = Space(
                name=sname,
                slug=slugify(sname),
                description=f"Auto-synced from Confluence space {space_key}",
                owner_id=self.user_id,
            )
            self.db.add(space)
            await self.db.flush()
            await self.db.refresh(space)

        # Find or create a default section
        result = await self.db.execute(
            select(Section).where(
                and_(Section.space_id == space.id, Section.name == "Synced Pages")
            )
        )
        section = result.scalar_one_or_none()
        if not section:
            section = Section(
                name="Synced Pages",
                slug=slugify("synced-pages"),
                space_id=space.id,
                description="Pages synced from Confluence",
            )
            self.db.add(section)
            await self.db.flush()
            await self.db.refresh(section)

        # Check if already synced
        result = await self.db.execute(
            select(SyncedConfluencePage).where(
                and_(
                    SyncedConfluencePage.user_id == self.user_id,
                    SyncedConfluencePage.confluence_page_id == confluence_page_id,
                )
            )
        )
        synced = result.scalar_one_or_none()

        if synced and synced.nexusops_page_id:
            # Update existing page
            result = await self.db.execute(
                select(Page).where(Page.id == synced.nexusops_page_id)
            )
            page = result.scalar_one_or_none()
            if page:
                page.title = page_data["title"]
                page.content = page_data["content"]
                synced.last_synced_at = datetime.now(timezone.utc)
                await self.db.flush()
                return {"action": "updated", "page_id": page.id, "title": page_data["title"]}

        # Create new page
        page = Page(
            title=page_data["title"],
            slug=slugify(page_data["title"]),
            content=page_data["content"],
            section_id=section.id,
            author_id=self.user_id,
            last_edited_by_id=self.user_id,
        )
        self.db.add(page)
        await self.db.flush()
        await self.db.refresh(page)

        # Track sync mapping
        if synced:
            synced.nexusops_page_id = page.id
            synced.last_synced_at = datetime.now(timezone.utc)
        else:
            synced = SyncedConfluencePage(
                user_id=self.user_id,
                confluence_page_id=confluence_page_id,
                confluence_space_key=space_key,
                confluence_title=page_data["title"],
                nexusops_page_id=page.id,
                sync_direction="pull",
            )
            self.db.add(synced)

        await self.db.flush()
        return {"action": "created", "page_id": page.id, "title": page_data["title"]}

    # ── sync: push NexusOps wiki → Confluence ─────────────────────

    async def push_page_to_confluence(self, nexusops_page_id: int) -> Dict:
        """Push a NexusOps wiki page back to Confluence (update existing)."""
        # Find the sync mapping
        result = await self.db.execute(
            select(SyncedConfluencePage).where(
                and_(
                    SyncedConfluencePage.user_id == self.user_id,
                    SyncedConfluencePage.nexusops_page_id == nexusops_page_id,
                )
            )
        )
        synced = result.scalar_one_or_none()
        if not synced:
            raise ValueError("This page is not synced with Confluence. Pull it first.")

        # Get NexusOps page content
        result = await self.db.execute(select(Page).where(Page.id == nexusops_page_id))
        page = result.scalar_one_or_none()
        if not page:
            raise ValueError("NexusOps page not found.")

        # Get current Confluence version
        current = await self.get_page_content(synced.confluence_page_id)
        new_version = current["version"] + 1

        token = await self._get_token()
        client = await self._client_for(token)
        try:
            resp = await client.put(
                f"/wiki/rest/api/content/{synced.confluence_page_id}",
                json={
                    "id": synced.confluence_page_id,
                    "type": "page",
                    "title": page.title,
                    "version": {"number": new_version},
                    "body": {
                        "storage": {
                            "value": page.content or "",
                            "representation": "storage",
                        }
                    },
                },
            )
            resp.raise_for_status()
            synced.last_synced_at = datetime.now(timezone.utc)
            synced.sync_direction = "push"
            await self.db.flush()
            return {
                "success": True,
                "confluence_page_id": synced.confluence_page_id,
                "new_version": new_version,
            }
        except httpx.HTTPStatusError as e:
            return {"success": False, "error": f"HTTP {e.response.status_code}: {e.response.text[:300]}"}
        finally:
            await self.close()
