"""AI Assistant API endpoints for content generation and improvement."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.services.ai_service import AIService

router = APIRouter(prefix="/ai", tags=["AI Assistant"])


class GenerateRequest(BaseModel):
    prompt: str
    context: str | None = None


class ImproveRequest(BaseModel):
    content: str
    instruction: str


class RewriteRequest(BaseModel):
    content: str
    style: str = "professional"


class SummarizeRequest(BaseModel):
    content: str
    max_length: int = 200


class TitleSuggestionRequest(BaseModel):
    content: str


class InlineEditRequest(BaseModel):
    selected_html: str
    instruction: str
    full_page_html: str | None = None


@router.post("/generate")
async def generate_content(
    data: GenerateRequest,
    user: User = Depends(get_current_user),
):
    """Generate new content based on a prompt.
    
    Example: "Write a technical overview of microservices architecture"
    """
    service = AIService()
    content = await service.generate_content(data.prompt, data.context)
    return {"content": content}


@router.post("/improve")
async def improve_content(
    data: ImproveRequest,
    user: User = Depends(get_current_user),
):
    """Improve existing content based on instructions.
    
    Example instruction: "Make it more concise", "Add code examples"
    """
    service = AIService()
    content = await service.improve_content(data.content, data.instruction)
    return {"content": content}


@router.post("/rewrite")
async def rewrite_content(
    data: RewriteRequest,
    user: User = Depends(get_current_user),
):
    """Rewrite content in a different style.
    
    Styles: professional, casual, technical, simple
    """
    service = AIService()
    content = await service.rewrite_content(data.content, data.style)
    return {"content": content}


@router.post("/summarize")
async def summarize_content(
    data: SummarizeRequest,
    user: User = Depends(get_current_user),
):
    """Generate a summary of the content."""
    service = AIService()
    summary = await service.summarize_content(data.content, data.max_length)
    return {"summary": summary}


@router.post("/suggest-title")
async def suggest_title(
    data: TitleSuggestionRequest,
    user: User = Depends(get_current_user),
):
    """Suggest a title based on content."""
    service = AIService()
    title = await service.suggest_title(data.content)
    return {"title": title}


@router.post("/inline-edit")
async def inline_edit(
    data: InlineEditRequest,
    user: User = Depends(get_current_user),
):
    """AI inline edit — rewrite selected text based on instruction.
    
    Used by the editor's right-click "Enhance with AI" and the AI sidebar.
    Returns replacement HTML for the selected fragment.
    """
    service = AIService()
    result = await service.inline_edit(
        data.selected_html, data.instruction, data.full_page_html
    )
    return {"content": result}
