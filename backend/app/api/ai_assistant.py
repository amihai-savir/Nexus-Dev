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


# ── Work-Item AI Endpoints ───────────────────────────────────────

class WriteStoryRequest(BaseModel):
    title: str
    context: str = ""
    item_type: str = "story"


class GenerateACRequest(BaseModel):
    title: str
    description: str = ""


class DecomposeRequest(BaseModel):
    title: str
    description: str = ""
    item_type: str = "epic"
    target_child_type: str = "feature"


class ValidateHierarchyRequest(BaseModel):
    items_json: str


class SuggestImprovementsRequest(BaseModel):
    title: str
    description: str = ""
    item_type: str = "story"


@router.post("/work/write-story")
async def write_story(
    data: WriteStoryRequest,
    user: User = Depends(get_current_user),
):
    """AI-generate a full user story body from a title.
    
    Returns description, acceptance_criteria, definition_of_done, story_points_suggestion.
    """
    service = AIService()
    result = await service.write_story(data.title, data.context, data.item_type)
    return result


@router.post("/work/generate-ac")
async def generate_acceptance_criteria(
    data: GenerateACRequest,
    user: User = Depends(get_current_user),
):
    """Generate Given/When/Then acceptance criteria for a work item."""
    service = AIService()
    ac = await service.generate_acceptance_criteria(data.title, data.description)
    return {"acceptance_criteria": ac}


@router.post("/work/decompose")
async def decompose_item(
    data: DecomposeRequest,
    user: User = Depends(get_current_user),
):
    """Decompose a large work item into 3-8 smaller child items."""
    service = AIService()
    children = await service.decompose_item(
        data.title, data.description, data.item_type, data.target_child_type
    )
    return {"children": children}


@router.post("/work/validate-hierarchy")
async def validate_hierarchy(
    data: ValidateHierarchyRequest,
    user: User = Depends(get_current_user),
):
    """Validate a work item hierarchy for completeness and Agile anti-patterns."""
    service = AIService()
    result = await service.validate_hierarchy(data.items_json)
    return result


@router.post("/work/suggest-improvements")
async def suggest_improvements(
    data: SuggestImprovementsRequest,
    user: User = Depends(get_current_user),
):
    """Suggest improvements for an existing work item."""
    service = AIService()
    result = await service.suggest_improvements(data.title, data.description, data.item_type)
    return result
