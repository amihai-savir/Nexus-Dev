import re
import hmac
import hashlib
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from fastapi import HTTPException
from typing import List, Optional
from datetime import datetime, timezone
from app.models.github import GitHubRepo, GitHubPR, GitHubCommit, GitHubBranch, PRStatus
from app.models.link import EntityLink, EntityType, LinkType, LinkConfidence
from app.models.work_item import WorkItem
from app.core.config import settings


# Regex to match ticket keys like NX-123, PROJ-456 in PR titles/branch names
TICKET_KEY_PATTERN = re.compile(r'([A-Z][A-Z0-9]+-\d+)')


class GitHubService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # --- Repos ---
    async def register_repo(self, repo_data: dict, user_id: int) -> GitHubRepo:
        result = await self.db.execute(
            select(GitHubRepo).where(GitHubRepo.github_id == repo_data["github_id"])
        )
        existing = result.scalar_one_or_none()
        if existing:
            raise HTTPException(status_code=409, detail="Repository already registered")

        repo = GitHubRepo(
            github_id=repo_data["github_id"],
            full_name=repo_data["full_name"],
            name=repo_data["name"],
            owner=repo_data["owner"],
            default_branch=repo_data.get("default_branch", "main"),
            html_url=repo_data["html_url"],
            description=repo_data.get("description"),
            is_private=repo_data.get("is_private", False),
            connected_by_user_id=user_id,
        )
        self.db.add(repo)
        await self.db.flush()
        await self.db.refresh(repo)
        return repo

    async def get_repos(self) -> List[GitHubRepo]:
        result = await self.db.execute(select(GitHubRepo).order_by(GitHubRepo.full_name))
        return list(result.scalars().all())

    async def get_repo(self, repo_id: int) -> GitHubRepo:
        result = await self.db.execute(select(GitHubRepo).where(GitHubRepo.id == repo_id))
        repo = result.scalar_one_or_none()
        if not repo:
            raise HTTPException(status_code=404, detail="Repository not found")
        return repo

    # --- PRs ---
    async def upsert_pr(self, pr_data: dict, repo_id: int) -> GitHubPR:
        result = await self.db.execute(
            select(GitHubPR).where(
                and_(GitHubPR.github_id == pr_data["id"], GitHubPR.repo_id == repo_id)
            )
        )
        pr = result.scalar_one_or_none()

        status_val = PRStatus.OPEN
        if pr_data.get("merged_at"):
            status_val = PRStatus.MERGED
        elif pr_data.get("state") == "closed":
            status_val = PRStatus.CLOSED

        if pr:
            pr.title = pr_data["title"]
            pr.body = pr_data.get("body")
            pr.status = status_val
            pr.head_branch = pr_data["head"]["ref"]
            pr.base_branch = pr_data["base"]["ref"]
            pr.labels = [l["name"] for l in pr_data.get("labels", [])]
            if pr_data.get("merged_at"):
                pr.merged_at = pr_data["merged_at"]
            if pr_data.get("closed_at"):
                pr.closed_at = pr_data["closed_at"]
        else:
            pr = GitHubPR(
                github_id=pr_data["id"],
                number=pr_data["number"],
                repo_id=repo_id,
                title=pr_data["title"],
                body=pr_data.get("body"),
                status=status_val,
                author=pr_data["user"]["login"],
                head_branch=pr_data["head"]["ref"],
                base_branch=pr_data["base"]["ref"],
                html_url=pr_data["html_url"],
                labels=[l["name"] for l in pr_data.get("labels", [])],
            )
            self.db.add(pr)

        await self.db.flush()
        await self.db.refresh(pr)

        # Auto-link to work items based on ticket keys in title/branch
        await self._auto_link_pr(pr)

        return pr

    async def _auto_link_pr(self, pr: GitHubPR) -> None:
        """Extract ticket keys from PR title and branch name, auto-link to work items."""
        text = f"{pr.title} {pr.head_branch}"
        keys = TICKET_KEY_PATTERN.findall(text)

        for key in keys:
            result = await self.db.execute(
                select(WorkItem).where(WorkItem.key == key)
            )
            work_item = result.scalar_one_or_none()
            if not work_item:
                continue

            # Determine source entity type from work item type
            entity_type_map = {
                "story": EntityType.STORY,
                "bug": EntityType.BUG,
                "feature": EntityType.FEATURE,
                "epic": EntityType.EPIC,
                "subtask": EntityType.SUBTASK,
                "initiative": EntityType.INITIATIVE,
            }
            source_type = entity_type_map.get(work_item.item_type.value, EntityType.STORY)

            # Check if link already exists
            existing = await self.db.execute(
                select(EntityLink).where(
                    and_(
                        EntityLink.source_entity_type == source_type,
                        EntityLink.source_entity_id == work_item.id,
                        EntityLink.target_entity_type == EntityType.PR,
                        EntityLink.target_entity_id == pr.id,
                    )
                )
            )
            if existing.scalar_one_or_none():
                continue

            link = EntityLink(
                source_entity_type=source_type,
                source_entity_id=work_item.id,
                target_entity_type=EntityType.PR,
                target_entity_id=pr.id,
                link_type=LinkType.IMPLEMENTS,
                confidence=LinkConfidence.AI_HIGH,
                confidence_score=0.95,
                description=f"Auto-linked from PR #{pr.number} title/branch",
                created_by_id=0,  # System user
            )
            self.db.add(link)
            pr.is_linked = True

        await self.db.flush()

    async def get_unlinked_prs(self) -> List[GitHubPR]:
        """Unlinked PR detector — find all PRs without a connected Story/Bug."""
        result = await self.db.execute(
            select(GitHubPR).where(
                and_(
                    GitHubPR.is_linked == False,
                    GitHubPR.status == PRStatus.OPEN,
                )
            ).order_by(GitHubPR.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_prs_for_repo(self, repo_id: int) -> List[GitHubPR]:
        result = await self.db.execute(
            select(GitHubPR).where(GitHubPR.repo_id == repo_id)
            .order_by(GitHubPR.created_at.desc())
        )
        return list(result.scalars().all())

    # --- Commits ---
    async def upsert_commit(self, commit_data: dict, repo_id: int) -> GitHubCommit:
        result = await self.db.execute(
            select(GitHubCommit).where(GitHubCommit.sha == commit_data["id"])
        )
        existing = result.scalar_one_or_none()
        if existing:
            return existing

        commit = GitHubCommit(
            sha=commit_data["id"],
            repo_id=repo_id,
            message=commit_data["message"],
            author=commit_data.get("author", {}).get("name", "unknown"),
            author_email=commit_data.get("author", {}).get("email"),
            html_url=commit_data["url"],
            committed_at=commit_data.get("timestamp", datetime.now(timezone.utc)),
        )
        self.db.add(commit)
        await self.db.flush()
        await self.db.refresh(commit)
        return commit

    # --- Webhook Verification ---
    @staticmethod
    def verify_webhook_signature(payload: bytes, signature: str) -> bool:
        if not settings.GITHUB_WEBHOOK_SECRET:
            return True  # No secret configured, skip verification
        expected = hmac.new(
            settings.GITHUB_WEBHOOK_SECRET.encode(),
            payload,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(f"sha256={expected}", signature)
