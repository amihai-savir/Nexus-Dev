"""GitHub REST API client for live PAT-based integration.

Uses GitHub REST API v3 with Personal Access Token auth.
Scans repos for .md files and recommends wiki imports.
"""
import logging
import base64
from typing import List, Dict, Optional, Any
from datetime import datetime, timezone

import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.models.integration import (
    IntegrationToken, IntegrationType, MarkdownRecommendation, SyncStatus,
)
from app.models.document import Space, Section, Page
from app.core.encryption import decrypt_token
from app.core.config import settings
from slugify import slugify

logger = logging.getLogger("nexusops.github_integration")

_TIMEOUT = httpx.Timeout(30.0, connect=10.0)


class GitHubIntegrationService:
    """Live GitHub integration via Personal Access Token."""

    def __init__(self, db: AsyncSession, user_id: int):
        self.db = db
        self.user_id = user_id
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_token(self) -> IntegrationToken:
        result = await self.db.execute(
            select(IntegrationToken).where(
                and_(
                    IntegrationToken.user_id == self.user_id,
                    IntegrationToken.integration_type == IntegrationType.GITHUB,
                )
            )
        )
        token = result.scalar_one_or_none()
        if not token:
            raise ValueError("No GitHub integration configured. Add your PAT in Settings → Integrations.")
        return token

    async def _client_for(self, token: IntegrationToken) -> httpx.AsyncClient:
        if self._client:
            return self._client
        pat = decrypt_token(token.encrypted_token)
        base_url = (token.base_url or settings.GITHUB_API_BASE).rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=base_url,
            timeout=_TIMEOUT,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {pat}",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        return self._client

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None

    # ── test connection ───────────────────────────────────────────

    async def test_connection(self) -> Dict[str, Any]:
        token = await self._get_token()
        client = await self._client_for(token)
        try:
            resp = await client.get("/user")
            resp.raise_for_status()
            data = resp.json()
            return {
                "success": True,
                "user": data.get("login", "unknown"),
                "name": data.get("name", ""),
                "repos": data.get("public_repos", 0) + data.get("total_private_repos", 0),
            }
        except httpx.HTTPStatusError as e:
            return {"success": False, "error": f"HTTP {e.response.status_code}: {e.response.text[:200]}"}
        except Exception as e:
            return {"success": False, "error": str(e)}
        finally:
            await self.close()

    # ── read from GitHub ──────────────────────────────────────────

    async def list_repos(self, per_page: int = 30) -> List[Dict]:
        """List repos the authenticated user has access to."""
        token = await self._get_token()
        client = await self._client_for(token)
        try:
            resp = await client.get(
                "/user/repos",
                params={"per_page": per_page, "sort": "updated", "direction": "desc"},
            )
            resp.raise_for_status()
            return [
                {
                    "id": r["id"],
                    "full_name": r["full_name"],
                    "name": r["name"],
                    "owner": r["owner"]["login"],
                    "description": r.get("description", ""),
                    "html_url": r["html_url"],
                    "default_branch": r.get("default_branch", "main"),
                    "is_private": r.get("private", False),
                    "updated_at": r.get("updated_at", ""),
                    "language": r.get("language", ""),
                    "stars": r.get("stargazers_count", 0),
                }
                for r in resp.json()
            ]
        finally:
            await self.close()

    async def get_recent_activity(self, limit: int = 20) -> List[Dict]:
        """Get recent events for the authenticated user."""
        token = await self._get_token()
        client = await self._client_for(token)
        try:
            # Get username first
            resp = await client.get("/user")
            resp.raise_for_status()
            username = resp.json()["login"]

            resp = await client.get(
                f"/users/{username}/received_events",
                params={"per_page": limit},
            )
            resp.raise_for_status()
            events = []
            for e in resp.json():
                events.append({
                    "id": e["id"],
                    "type": e["type"],
                    "repo": e.get("repo", {}).get("name", ""),
                    "actor": e.get("actor", {}).get("login", ""),
                    "created_at": e.get("created_at", ""),
                    "payload_action": e.get("payload", {}).get("action", ""),
                    "source": "github_event",
                })
            return events
        finally:
            await self.close()

    # ── markdown file scanning ────────────────────────────────────

    async def scan_repo_for_markdown(self, repo_full_name: str) -> List[Dict]:
        """Scan a repo's default branch for .md files and store recommendations."""
        token = await self._get_token()
        client = await self._client_for(token)
        try:
            # Get repo tree (recursive)
            resp = await client.get(f"/repos/{repo_full_name}/git/trees/HEAD", params={"recursive": "1"})
            resp.raise_for_status()
            tree = resp.json().get("tree", [])

            md_files = []
            for item in tree:
                if item.get("type") == "blob" and item["path"].lower().endswith(".md"):
                    md_files.append({
                        "path": item["path"],
                        "sha": item.get("sha", ""),
                        "size": item.get("size", 0),
                    })

            # Store/update recommendations
            recommendations = []
            for md in md_files:
                result = await self.db.execute(
                    select(MarkdownRecommendation).where(
                        and_(
                            MarkdownRecommendation.user_id == self.user_id,
                            MarkdownRecommendation.repo_full_name == repo_full_name,
                            MarkdownRecommendation.file_path == md["path"],
                        )
                    )
                )
                existing = result.scalar_one_or_none()
                if existing:
                    existing.sha = md["sha"]
                    existing.file_size = md["size"]
                else:
                    rec = MarkdownRecommendation(
                        user_id=self.user_id,
                        repo_full_name=repo_full_name,
                        file_path=md["path"],
                        file_name=md["path"].split("/")[-1],
                        file_size=md["size"],
                        sha=md["sha"],
                    )
                    self.db.add(rec)

                recommendations.append({
                    "repo": repo_full_name,
                    "path": md["path"],
                    "name": md["path"].split("/")[-1],
                    "size": md["size"],
                })

            await self.db.flush()
            return recommendations
        finally:
            await self.close()

    async def get_markdown_recommendations(self) -> List[Dict]:
        """Get all un-imported markdown recommendations for this user."""
        result = await self.db.execute(
            select(MarkdownRecommendation).where(
                and_(
                    MarkdownRecommendation.user_id == self.user_id,
                    MarkdownRecommendation.is_imported == False,
                )
            ).order_by(MarkdownRecommendation.discovered_at.desc())
        )
        recs = result.scalars().all()
        return [
            {
                "id": r.id,
                "repo": r.repo_full_name,
                "path": r.file_path,
                "name": r.file_name,
                "size": r.file_size,
                "discovered_at": r.discovered_at.isoformat() if r.discovered_at else "",
            }
            for r in recs
        ]

    async def import_markdown_to_wiki(self, recommendation_id: int) -> Dict:
        """Fetch a markdown file from GitHub and create a NexusOps wiki page."""
        result = await self.db.execute(
            select(MarkdownRecommendation).where(
                and_(
                    MarkdownRecommendation.id == recommendation_id,
                    MarkdownRecommendation.user_id == self.user_id,
                )
            )
        )
        rec = result.scalar_one_or_none()
        if not rec:
            raise ValueError("Recommendation not found.")
        if rec.is_imported:
            raise ValueError("This file has already been imported.")

        # Fetch file content from GitHub
        token = await self._get_token()
        client = await self._client_for(token)
        try:
            resp = await client.get(
                f"/repos/{rec.repo_full_name}/contents/{rec.file_path}",
            )
            resp.raise_for_status()
            data = resp.json()
            content_b64 = data.get("content", "")
            content = base64.b64decode(content_b64).decode("utf-8", errors="replace")
        finally:
            await self.close()

        # Convert markdown to simple HTML
        html_content = _markdown_to_html(content)

        # Find or create space for the repo
        space_name = f"GitHub: {rec.repo_full_name}"
        result = await self.db.execute(select(Space).where(Space.name == space_name))
        space = result.scalar_one_or_none()
        if not space:
            space = Space(
                name=space_name,
                slug=slugify(space_name),
                description=f"Wiki pages imported from GitHub repo {rec.repo_full_name}",
                owner_id=self.user_id,
            )
            self.db.add(space)
            await self.db.flush()
            await self.db.refresh(space)

        # Find or create section
        result = await self.db.execute(
            select(Section).where(
                and_(Section.space_id == space.id, Section.name == "Imported Docs")
            )
        )
        section = result.scalar_one_or_none()
        if not section:
            section = Section(
                name="Imported Docs",
                slug=slugify("imported-docs"),
                space_id=space.id,
                description="Markdown files imported from GitHub",
            )
            self.db.add(section)
            await self.db.flush()
            await self.db.refresh(section)

        # Create wiki page
        title = rec.file_name.replace(".md", "").replace("-", " ").replace("_", " ").title()
        page = Page(
            title=title,
            slug=slugify(title),
            content=html_content,
            section_id=section.id,
            author_id=self.user_id,
            last_edited_by_id=self.user_id,
        )
        self.db.add(page)
        await self.db.flush()
        await self.db.refresh(page)

        # Mark as imported
        rec.is_imported = True
        rec.nexusops_page_id = page.id
        await self.db.flush()

        return {
            "page_id": page.id,
            "title": title,
            "repo": rec.repo_full_name,
            "file_path": rec.file_path,
        }


def _markdown_to_html(md_text: str) -> str:
    """Simple markdown → HTML conversion (headings, bold, italic, code, links, lists)."""
    import re
    lines = md_text.split("\n")
    html_lines = []
    in_code_block = False
    in_list = False

    for line in lines:
        # Code blocks
        if line.strip().startswith("```"):
            if in_code_block:
                html_lines.append("</code></pre>")
                in_code_block = False
            else:
                lang = line.strip().lstrip("`").strip()
                html_lines.append(f'<pre><code class="language-{lang}">' if lang else "<pre><code>")
                in_code_block = True
            continue

        if in_code_block:
            html_lines.append(line)
            continue

        # Close list if line is empty
        if not line.strip() and in_list:
            html_lines.append("</ul>")
            in_list = False

        # Headings
        if line.startswith("######"):
            html_lines.append(f"<h6>{line[6:].strip()}</h6>")
        elif line.startswith("#####"):
            html_lines.append(f"<h5>{line[5:].strip()}</h5>")
        elif line.startswith("####"):
            html_lines.append(f"<h4>{line[4:].strip()}</h4>")
        elif line.startswith("###"):
            html_lines.append(f"<h3>{line[3:].strip()}</h3>")
        elif line.startswith("##"):
            html_lines.append(f"<h2>{line[2:].strip()}</h2>")
        elif line.startswith("#"):
            html_lines.append(f"<h1>{line[1:].strip()}</h1>")
        # Unordered lists
        elif line.strip().startswith("- ") or line.strip().startswith("* "):
            if not in_list:
                html_lines.append("<ul>")
                in_list = True
            content = line.strip()[2:]
            html_lines.append(f"<li>{_inline_format(content)}</li>")
        # Empty line
        elif not line.strip():
            html_lines.append("")
        # Regular paragraph
        else:
            html_lines.append(f"<p>{_inline_format(line)}</p>")

    if in_list:
        html_lines.append("</ul>")
    if in_code_block:
        html_lines.append("</code></pre>")

    return "\n".join(html_lines)


def _inline_format(text: str) -> str:
    """Apply inline markdown formatting."""
    import re
    # Bold
    text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
    text = re.sub(r'__(.+?)__', r'<strong>\1</strong>', text)
    # Italic
    text = re.sub(r'\*(.+?)\*', r'<em>\1</em>', text)
    text = re.sub(r'_(.+?)_', r'<em>\1</em>', text)
    # Inline code
    text = re.sub(r'`(.+?)`', r'<code>\1</code>', text)
    # Links
    text = re.sub(r'\[(.+?)\]\((.+?)\)', r'<a href="\2">\1</a>', text)
    return text
