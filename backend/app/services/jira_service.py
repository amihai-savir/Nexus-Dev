"""Jira Cloud REST API client for live integration.

Uses Jira Cloud REST API v3 with email + API token auth.
Docs: https://developer.atlassian.com/cloud/jira/platform/rest/v3/
"""
import logging
from typing import List, Dict, Optional, Any
from datetime import datetime, timezone

import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.models.integration import (
    IntegrationToken, IntegrationType, SyncedJiraIssue, SyncStatus,
)
from app.models.work_item import WorkItem, WorkItemType, WorkItemStatus, WorkItemPriority
from app.core.encryption import decrypt_token

logger = logging.getLogger("nexusops.jira")

_TIMEOUT = httpx.Timeout(30.0, connect=10.0)

# Map Jira issue types → NexusOps item types
_TYPE_MAP = {
    "epic": WorkItemType.EPIC,
    "story": WorkItemType.STORY,
    "bug": WorkItemType.BUG,
    "task": WorkItemType.STORY,
    "sub-task": WorkItemType.SUBTASK,
    "subtask": WorkItemType.SUBTASK,
    "feature": WorkItemType.FEATURE,
    "initiative": WorkItemType.INITIATIVE,
}

# Map Jira statuses → NexusOps statuses
_STATUS_MAP = {
    "to do": WorkItemStatus.TODO,
    "open": WorkItemStatus.TODO,
    "new": WorkItemStatus.TODO,
    "in progress": WorkItemStatus.IN_PROGRESS,
    "in review": WorkItemStatus.IN_REVIEW,
    "done": WorkItemStatus.DONE,
    "closed": WorkItemStatus.DONE,
    "resolved": WorkItemStatus.DONE,
    "blocked": WorkItemStatus.BLOCKED,
}

# Map Jira priorities → NexusOps priorities
_PRIORITY_MAP = {
    "highest": WorkItemPriority.CRITICAL,
    "high": WorkItemPriority.HIGH,
    "medium": WorkItemPriority.MEDIUM,
    "low": WorkItemPriority.LOW,
    "lowest": WorkItemPriority.LOW,
}


class JiraService:
    """Live Jira Cloud integration."""

    def __init__(self, db: AsyncSession, user_id: int):
        self.db = db
        self.user_id = user_id
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_token(self) -> IntegrationToken:
        result = await self.db.execute(
            select(IntegrationToken).where(
                and_(
                    IntegrationToken.user_id == self.user_id,
                    IntegrationToken.integration_type == IntegrationType.JIRA,
                )
            )
        )
        token = result.scalar_one_or_none()
        if not token:
            raise ValueError("No Jira integration configured. Add your token in Settings → Integrations.")
        return token

    async def _client_for(self, token: IntegrationToken) -> httpx.AsyncClient:
        if self._client:
            return self._client
        base_url = (token.base_url or "").rstrip("/")
        if not base_url:
            raise ValueError("Jira base URL is not configured.")
        api_token = decrypt_token(token.encrypted_token)
        username = token.username or ""
        self._client = httpx.AsyncClient(
            base_url=base_url,
            auth=(username, api_token),
            timeout=_TIMEOUT,
            headers={"Accept": "application/json", "Content-Type": "application/json"},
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
            resp = await client.get("/rest/api/3/myself")
            resp.raise_for_status()
            data = resp.json()
            return {
                "success": True,
                "user": data.get("displayName", data.get("emailAddress", "unknown")),
                "base_url": token.base_url,
            }
        except httpx.HTTPStatusError as e:
            return {"success": False, "error": f"HTTP {e.response.status_code}: {e.response.text[:200]}"}
        except Exception as e:
            return {"success": False, "error": str(e)}
        finally:
            await self.close()

    # ── read from Jira ────────────────────────────────────────────

    async def list_projects(self) -> List[Dict]:
        """List Jira projects the user has access to."""
        token = await self._get_token()
        client = await self._client_for(token)
        try:
            resp = await client.get("/rest/api/3/project/search", params={"maxResults": 50})
            resp.raise_for_status()
            data = resp.json()
            return [
                {
                    "id": p["id"],
                    "key": p["key"],
                    "name": p["name"],
                    "style": p.get("style", "classic"),
                    "lead": p.get("lead", {}).get("displayName", ""),
                }
                for p in data.get("values", [])
            ]
        finally:
            await self.close()

    async def list_issues(self, project_key: str, max_results: int = 50) -> List[Dict]:
        """List issues in a Jira project, ordered by updated desc."""
        token = await self._get_token()
        client = await self._client_for(token)
        try:
            jql = f'project="{project_key}" ORDER BY updated DESC'
            resp = await client.get(
                "/rest/api/3/search",
                params={
                    "jql": jql,
                    "maxResults": max_results,
                    "fields": "summary,status,issuetype,priority,assignee,reporter,updated,created,labels,story_points",
                },
            )
            resp.raise_for_status()
            data = resp.json()
            issues = []
            for issue in data.get("issues", []):
                fields = issue.get("fields", {})
                issues.append({
                    "key": issue["key"],
                    "id": issue["id"],
                    "summary": fields.get("summary", ""),
                    "status": fields.get("status", {}).get("name", ""),
                    "issue_type": fields.get("issuetype", {}).get("name", ""),
                    "priority": fields.get("priority", {}).get("name", ""),
                    "assignee": (fields.get("assignee") or {}).get("displayName", "Unassigned"),
                    "reporter": (fields.get("reporter") or {}).get("displayName", ""),
                    "updated": fields.get("updated", ""),
                    "created": fields.get("created", ""),
                    "labels": fields.get("labels", []),
                })
            return issues
        finally:
            await self.close()

    async def get_issue_detail(self, issue_key: str) -> Dict:
        """Get a single Jira issue with full detail."""
        token = await self._get_token()
        client = await self._client_for(token)
        try:
            resp = await client.get(
                f"/rest/api/3/issue/{issue_key}",
                params={"expand": "renderedFields"},
            )
            resp.raise_for_status()
            data = resp.json()
            fields = data.get("fields", {})
            rendered = data.get("renderedFields", {})
            return {
                "key": data["key"],
                "id": data["id"],
                "summary": fields.get("summary", ""),
                "description": rendered.get("description", fields.get("description", "")),
                "status": fields.get("status", {}).get("name", ""),
                "issue_type": fields.get("issuetype", {}).get("name", ""),
                "priority": fields.get("priority", {}).get("name", ""),
                "assignee": (fields.get("assignee") or {}).get("displayName", "Unassigned"),
                "reporter": (fields.get("reporter") or {}).get("displayName", ""),
                "labels": fields.get("labels", []),
                "updated": fields.get("updated", ""),
                "created": fields.get("created", ""),
            }
        finally:
            await self.close()

    async def get_recent_updates(self, limit: int = 20) -> List[Dict]:
        """Fetch recently updated issues across all projects."""
        token = await self._get_token()
        client = await self._client_for(token)
        try:
            resp = await client.get(
                "/rest/api/3/search",
                params={
                    "jql": "ORDER BY updated DESC",
                    "maxResults": limit,
                    "fields": "summary,status,issuetype,priority,assignee,updated,project",
                },
            )
            resp.raise_for_status()
            data = resp.json()
            items = []
            for issue in data.get("issues", []):
                fields = issue.get("fields", {})
                items.append({
                    "key": issue["key"],
                    "summary": fields.get("summary", ""),
                    "status": fields.get("status", {}).get("name", ""),
                    "issue_type": fields.get("issuetype", {}).get("name", ""),
                    "priority": fields.get("priority", {}).get("name", ""),
                    "assignee": (fields.get("assignee") or {}).get("displayName", "Unassigned"),
                    "updated": fields.get("updated", ""),
                    "project_key": fields.get("project", {}).get("key", ""),
                    "project_name": fields.get("project", {}).get("name", ""),
                    "type": "jira_issue",
                })
            return items
        finally:
            await self.close()

    # ── sync: pull Jira → NexusOps work items ─────────────────────

    async def sync_issue_to_work_item(self, issue_key: str, project_key: str = "NX") -> Dict:
        """Pull a single Jira issue into NexusOps as a work item."""
        issue = await self.get_issue_detail(issue_key)

        # Map types
        jira_type = (issue.get("issue_type") or "story").lower()
        item_type = _TYPE_MAP.get(jira_type, WorkItemType.STORY)

        jira_status = (issue.get("status") or "to do").lower()
        item_status = _STATUS_MAP.get(jira_status, WorkItemStatus.TODO)

        jira_priority = (issue.get("priority") or "medium").lower()
        item_priority = _PRIORITY_MAP.get(jira_priority, WorkItemPriority.MEDIUM)

        # Check if already synced
        result = await self.db.execute(
            select(SyncedJiraIssue).where(
                and_(
                    SyncedJiraIssue.user_id == self.user_id,
                    SyncedJiraIssue.jira_issue_key == issue_key,
                )
            )
        )
        synced = result.scalar_one_or_none()

        if synced and synced.nexusops_work_item_id:
            # Update existing
            result = await self.db.execute(
                select(WorkItem).where(WorkItem.id == synced.nexusops_work_item_id)
            )
            wi = result.scalar_one_or_none()
            if wi:
                wi.title = issue["summary"]
                wi.description = issue.get("description", "")
                wi.status = item_status
                wi.priority = item_priority
                synced.last_synced_at = datetime.now(timezone.utc)
                await self.db.flush()
                return {"action": "updated", "work_item_id": wi.id, "key": wi.key}

        # Create new work item
        wi = WorkItem(
            key=f"{project_key}-{issue_key.split('-')[-1]}",
            title=issue["summary"],
            description=issue.get("description", ""),
            item_type=item_type,
            status=item_status,
            priority=item_priority,
            project_key=project_key,
            reporter_id=self.user_id,
            labels=issue.get("labels", []),
            custom_fields={"jira_key": issue_key, "jira_assignee": issue.get("assignee", "")},
        )
        self.db.add(wi)
        await self.db.flush()
        await self.db.refresh(wi)

        # Track sync mapping
        if synced:
            synced.nexusops_work_item_id = wi.id
            synced.last_synced_at = datetime.now(timezone.utc)
        else:
            synced = SyncedJiraIssue(
                user_id=self.user_id,
                jira_issue_key=issue_key,
                jira_project_key=issue_key.split("-")[0],
                jira_summary=issue["summary"],
                nexusops_work_item_id=wi.id,
                sync_direction="pull",
            )
            self.db.add(synced)

        await self.db.flush()
        return {"action": "created", "work_item_id": wi.id, "key": wi.key}

    # ── sync: push NexusOps → Jira ────────────────────────────────

    async def push_work_item_to_jira(self, work_item_id: int) -> Dict:
        """Push a NexusOps work item back to Jira (update existing)."""
        result = await self.db.execute(
            select(SyncedJiraIssue).where(
                and_(
                    SyncedJiraIssue.user_id == self.user_id,
                    SyncedJiraIssue.nexusops_work_item_id == work_item_id,
                )
            )
        )
        synced = result.scalar_one_or_none()
        if not synced:
            raise ValueError("This work item is not synced with Jira. Pull the issue first.")

        result = await self.db.execute(select(WorkItem).where(WorkItem.id == work_item_id))
        wi = result.scalar_one_or_none()
        if not wi:
            raise ValueError("Work item not found.")

        token = await self._get_token()
        client = await self._client_for(token)
        try:
            # Update summary and description
            payload: Dict[str, Any] = {
                "fields": {
                    "summary": wi.title,
                }
            }
            if wi.description:
                payload["fields"]["description"] = {
                    "type": "doc",
                    "version": 1,
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [{"type": "text", "text": wi.description[:30000]}],
                        }
                    ],
                }

            resp = await client.put(
                f"/rest/api/3/issue/{synced.jira_issue_key}",
                json=payload,
            )
            resp.raise_for_status()

            synced.last_synced_at = datetime.now(timezone.utc)
            synced.sync_direction = "push"
            await self.db.flush()
            return {"success": True, "jira_key": synced.jira_issue_key}
        except httpx.HTTPStatusError as e:
            return {"success": False, "error": f"HTTP {e.response.status_code}: {e.response.text[:300]}"}
        finally:
            await self.close()
