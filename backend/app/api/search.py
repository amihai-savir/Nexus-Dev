from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.search import SearchQuery, SearchResponse
from app.services.search_service import SearchService

router = APIRouter(prefix="/search", tags=["Search & Discovery"])


@router.post("/", response_model=SearchResponse)
async def search(
    query: SearchQuery,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = SearchService(db)
    return await service.search(query)
