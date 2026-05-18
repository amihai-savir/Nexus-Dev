from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.github import (
    GitHubRepoCreate, GitHubRepoResponse, GitHubPRResponse,
    GitHubCommitResponse, UnlinkedPRResponse,
)
from app.services.github_service import GitHubService

router = APIRouter(prefix="/github", tags=["GitHub Integration"])


# --- Repos ---
@router.post("/repos", response_model=GitHubRepoResponse, status_code=201)
async def register_repo(
    data: GitHubRepoCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = GitHubService(db)
    return await service.register_repo(data.model_dump(), user.id)


@router.get("/repos", response_model=List[GitHubRepoResponse])
async def list_repos(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = GitHubService(db)
    return await service.get_repos()


@router.get("/repos/{repo_id}", response_model=GitHubRepoResponse)
async def get_repo(
    repo_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = GitHubService(db)
    return await service.get_repo(repo_id)


@router.get("/repos/{repo_id}/prs", response_model=List[GitHubPRResponse])
async def list_prs(
    repo_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = GitHubService(db)
    return await service.get_prs_for_repo(repo_id)


# --- Unlinked PR Detector ---
@router.get("/unlinked-prs", response_model=List[UnlinkedPRResponse])
async def get_unlinked_prs(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = GitHubService(db)
    prs = await service.get_unlinked_prs()
    return [
        UnlinkedPRResponse(
            pr_id=pr.id,
            pr_number=pr.number,
            title=pr.title,
            html_url=pr.html_url,
            repo_full_name="",  # Would need a join in production
            author=pr.author,
            created_at=pr.created_at,
        )
        for pr in prs
    ]


# --- Webhook ---
@router.post("/webhook")
async def github_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Handle GitHub webhook events for auto-linking PRs, commits, and branches."""
    payload = await request.json()
    event_type = request.headers.get("X-GitHub-Event", "")
    signature = request.headers.get("X-Hub-Signature-256", "")

    # Verify signature
    body = await request.body()
    if not GitHubService.verify_webhook_signature(body, signature):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    service = GitHubService(db)

    if event_type == "pull_request":
        pr_data = payload.get("pull_request", {})
        repo_data = payload.get("repository", {})
        # Find repo
        from sqlalchemy import select
        from app.models.github import GitHubRepo
        result = await db.execute(
            select(GitHubRepo).where(GitHubRepo.github_id == repo_data.get("id"))
        )
        repo = result.scalar_one_or_none()
        if repo:
            await service.upsert_pr(pr_data, repo.id)

    elif event_type == "push":
        commits = payload.get("commits", [])
        repo_data = payload.get("repository", {})
        from sqlalchemy import select
        from app.models.github import GitHubRepo
        result = await db.execute(
            select(GitHubRepo).where(GitHubRepo.github_id == repo_data.get("id"))
        )
        repo = result.scalar_one_or_none()
        if repo:
            for commit_data in commits:
                await service.upsert_commit(commit_data, repo.id)

    return {"status": "ok", "event": event_type}
