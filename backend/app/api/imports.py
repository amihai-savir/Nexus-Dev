"""API routes for importing Confluence and Jira data."""
from fastapi import APIRouter, Depends, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.services.import_service import ImportService

router = APIRouter(prefix="/import", tags=["Data Import"])

MAX_UPLOAD_SIZE = 200 * 1024 * 1024  # 200 MB


@router.post("/confluence")
async def import_confluence(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Import a Confluence export.

    Accepts:
      - `.xml` — Confluence XML export (entities.xml)
      - `.zip` — Confluence HTML export or ZIP containing entities.xml

    Creates Spaces → Sections → Pages with full content and version history.
    """
    contents = await file.read()
    if len(contents) > MAX_UPLOAD_SIZE:
        from fastapi import HTTPException
        raise HTTPException(413, f"File too large. Max {MAX_UPLOAD_SIZE // (1024*1024)} MB")

    service = ImportService(db)
    result = await service.import_confluence(contents, file.filename or "export.zip", user.id)
    return {
        "message": "Confluence import completed",
        "filename": file.filename,
        **result,
    }


@router.post("/jira")
async def import_jira(
    file: UploadFile = File(...),
    project_key: str = Form("IMP"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Import a Jira export.

    Accepts:
      - `.csv` — Jira CSV export (from Jira issue navigator → Export → CSV)
      - `.json` — Jira REST API JSON export (e.g. /rest/api/2/search results)

    Creates Board, Sprints, and Work Items with all original Jira data preserved in custom_fields.

    **project_key** — The project key to assign (e.g. "NX", "PROJ"). Defaults to "IMP".
    """
    contents = await file.read()
    if len(contents) > MAX_UPLOAD_SIZE:
        from fastapi import HTTPException
        raise HTTPException(413, f"File too large. Max {MAX_UPLOAD_SIZE // (1024*1024)} MB")

    service = ImportService(db)
    result = await service.import_jira(contents, file.filename or "export.csv", user.id, project_key)
    return {
        "message": "Jira import completed",
        "filename": file.filename,
        "project_key": project_key,
        **result,
    }
