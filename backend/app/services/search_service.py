import time
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, func, text
from typing import List, Optional
from app.models.document import Page
from app.models.work_item import WorkItem
from app.models.github import GitHubPR, GitHubCommit
from app.models.link import EntityType
from app.schemas.search import SearchQuery, SearchResult, SearchResponse


class SearchService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def search(self, query: SearchQuery) -> SearchResponse:
        """Unified hybrid search across all entity types using PostgreSQL full-text search."""
        start_time = time.time()
        results: List[SearchResult] = []

        entity_types = query.entity_types
        if not entity_types:
            entity_types = [
                EntityType.PAGE, EntityType.STORY, EntityType.BUG,
                EntityType.FEATURE, EntityType.EPIC, EntityType.PR,
                EntityType.COMMIT,
            ]

        search_term = query.query.strip()

        # Search Pages
        if any(et in entity_types for et in [EntityType.PAGE, EntityType.DESIGN_DOC]):
            page_results = await self._search_pages(search_term, query)
            results.extend(page_results)

        # Search Work Items
        work_types = [EntityType.STORY, EntityType.BUG, EntityType.FEATURE,
                      EntityType.EPIC, EntityType.INITIATIVE, EntityType.SUBTASK]
        if any(et in entity_types for et in work_types):
            wi_results = await self._search_work_items(search_term, query)
            results.extend(wi_results)

        # Search PRs
        if EntityType.PR in entity_types:
            pr_results = await self._search_prs(search_term, query)
            results.extend(pr_results)

        # Search Commits
        if EntityType.COMMIT in entity_types:
            commit_results = await self._search_commits(search_term, query)
            results.extend(commit_results)

        # Sort by score descending
        results.sort(key=lambda r: r.score, reverse=True)

        # Apply pagination
        total = len(results)
        results = results[query.offset: query.offset + query.limit]

        took_ms = (time.time() - start_time) * 1000

        return SearchResponse(
            results=results,
            total=total,
            query=query.query,
            took_ms=round(took_ms, 2),
        )

    async def _search_pages(self, term: str, query: SearchQuery) -> List[SearchResult]:
        results = []
        like_term = f"%{term}%"
        stmt = select(Page).where(
            or_(
                Page.title.ilike(like_term),
                Page.content_plain.ilike(like_term),
            )
        ).limit(query.limit)

        result = await self.db.execute(stmt)
        for page in result.scalars().all():
            score = 1.0 if term.lower() in (page.title or "").lower() else 0.7
            snippet = self._extract_snippet(page.content_plain, term)
            results.append(SearchResult(
                entity_type=EntityType.PAGE,
                entity_id=page.id,
                title=page.title,
                snippet=snippet,
                score=score,
                metadata={"section_id": page.section_id, "staleness": page.staleness_status.value if page.staleness_status else None},
                created_at=page.created_at,
                updated_at=page.updated_at,
            ))
        return results

    async def _search_work_items(self, term: str, query: SearchQuery) -> List[SearchResult]:
        results = []
        like_term = f"%{term}%"
        stmt = select(WorkItem).where(
            or_(
                WorkItem.title.ilike(like_term),
                WorkItem.description.ilike(like_term),
                WorkItem.key.ilike(like_term),
            )
        )
        if query.project_key:
            stmt = stmt.where(WorkItem.project_key == query.project_key)
        if query.status:
            stmt = stmt.where(WorkItem.status == query.status)
        if query.author_id:
            stmt = stmt.where(WorkItem.reporter_id == query.author_id)
        stmt = stmt.limit(query.limit)

        result = await self.db.execute(stmt)
        for item in result.scalars().all():
            score = 1.0 if term.lower() in (item.key or "").lower() else 0.8
            entity_type_map = {
                "story": EntityType.STORY,
                "bug": EntityType.BUG,
                "feature": EntityType.FEATURE,
                "epic": EntityType.EPIC,
                "initiative": EntityType.INITIATIVE,
                "subtask": EntityType.SUBTASK,
            }
            results.append(SearchResult(
                entity_type=entity_type_map.get(item.item_type.value, EntityType.STORY),
                entity_id=item.id,
                title=f"[{item.key}] {item.title}",
                snippet=self._extract_snippet(item.description, term),
                score=score,
                metadata={
                    "status": item.status.value if item.status else None,
                    "priority": item.priority.value if item.priority else None,
                    "project_key": item.project_key,
                },
                created_at=item.created_at,
                updated_at=item.updated_at,
            ))
        return results

    async def _search_prs(self, term: str, query: SearchQuery) -> List[SearchResult]:
        results = []
        like_term = f"%{term}%"
        stmt = select(GitHubPR).where(
            or_(
                GitHubPR.title.ilike(like_term),
                GitHubPR.body.ilike(like_term),
            )
        ).limit(query.limit)

        result = await self.db.execute(stmt)
        for pr in result.scalars().all():
            results.append(SearchResult(
                entity_type=EntityType.PR,
                entity_id=pr.id,
                title=f"PR #{pr.number}: {pr.title}",
                snippet=self._extract_snippet(pr.body, term),
                score=0.7,
                metadata={"status": pr.status.value, "is_linked": pr.is_linked},
                created_at=pr.created_at,
                updated_at=pr.updated_at,
            ))
        return results

    async def _search_commits(self, term: str, query: SearchQuery) -> List[SearchResult]:
        results = []
        like_term = f"%{term}%"
        stmt = select(GitHubCommit).where(
            or_(
                GitHubCommit.message.ilike(like_term),
                GitHubCommit.sha.ilike(like_term),
            )
        ).limit(query.limit)

        result = await self.db.execute(stmt)
        for commit in result.scalars().all():
            results.append(SearchResult(
                entity_type=EntityType.COMMIT,
                entity_id=commit.id,
                title=f"{commit.sha[:8]}: {commit.message[:100]}",
                snippet=commit.message[:200],
                score=0.6,
                metadata={"author": commit.author},
                created_at=commit.created_at,
            ))
        return results

    def _extract_snippet(self, text: Optional[str], term: str, window: int = 100) -> Optional[str]:
        if not text:
            return None
        lower_text = text.lower()
        idx = lower_text.find(term.lower())
        if idx == -1:
            return text[:200]
        start = max(0, idx - window)
        end = min(len(text), idx + len(term) + window)
        snippet = text[start:end]
        if start > 0:
            snippet = "..." + snippet
        if end < len(text):
            snippet = snippet + "..."
        return snippet
