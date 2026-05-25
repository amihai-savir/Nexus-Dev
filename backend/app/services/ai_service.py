"""AI Assistant service — uses pluggable LLM provider framework.

The active provider is configured via Settings API (persisted in DB)
or falls back to environment variables / mock mode.

Provider implementations live in app/services/llm_providers/.
"""
import json
import logging
import asyncio
from typing import Optional

from app.services.llm_providers.registry import get_provider, reset_provider
from app.services.llm_providers.mock_provider import _mock_response

logger = logging.getLogger("nexusops.ai")

# ── Rate-limit retry helper ──────────────────────────────────────
MAX_RETRIES = 5
INITIAL_DELAY = 5
MAX_DELAY = 60


async def _load_provider():
    """Load provider config from DB and return the active provider instance.

    Uses a lightweight async import to avoid circular deps at module level.
    Falls back to mock if DB is unavailable or no provider configured.
    """
    try:
        from app.core.database import async_session
        from app.models.settings import AppSetting
        from sqlalchemy import select

        async with async_session() as session:
            result = await session.execute(select(AppSetting).where(AppSetting.key == "llm.provider"))
            row = result.scalar_one_or_none()
            provider_key = row.value if row else None

            config = {}
            result2 = await session.execute(select(AppSetting).where(AppSetting.key == "llm.config"))
            row2 = result2.scalar_one_or_none()
            if row2:
                config = json.loads(row2.value)

        return get_provider(provider_key, config)
    except Exception as e:
        logger.debug(f"Could not load provider from DB ({e}) — using default")
        return get_provider()


async def _chat(system: str, user: str, retry: int = 0) -> str:
    """Send a chat completion request via the active LLM provider.

    Includes timeout fallback, exponential-backoff retry on rate limits,
    and graceful fallback to mock on connection errors.
    """
    provider = await _load_provider()

    if not provider.is_available():
        logger.warning(f"Provider {provider.display_name} unavailable — using mock")
        return _mock_response(user)

    try:
        return await provider.chat(system, user)
    except asyncio.TimeoutError:
        logger.warning("LLM call timed out — falling back to mock")
        return _mock_response(user)
    except Exception as e:
        err = str(e)
        is_rate = any(k in err.lower() for k in ["429", "rate limit", "too many requests", "throttle"])
        if is_rate and retry < MAX_RETRIES:
            delay = min(INITIAL_DELAY * (2 ** retry), MAX_DELAY)
            logger.warning(f"Rate-limited — waiting {delay}s (attempt {retry+1}/{MAX_RETRIES})")
            await asyncio.sleep(delay)
            return await _chat(system, user, retry + 1)
        is_conn = any(k in err.lower() for k in ["connection error", "connection refused", "connect", "timeout", "unreachable"])
        if is_conn:
            logger.warning(f"LLM connection failed — falling back to mock: {e}")
            return _mock_response(user)
        logger.error(f"LLM error: {e}")
        raise


# ── Public AI Service ────────────────────────────────────────────
class AIService:
    """Content AI service — uses pluggable LLM provider framework."""

    SYSTEM_EDITOR = """You are an expert writing assistant inside a rich-text document editor.
You receive HTML content from the user's document and an instruction.
Return ONLY the improved/rewritten HTML. Do NOT wrap in markdown code fences.
Preserve the existing HTML tags and structure (headings, lists, bold, italic, etc.).
If the instruction asks to enhance, make the text clearer, more engaging, and professional.
Keep the same language as the original."""

    async def generate_content(self, prompt: str, context: Optional[str] = None) -> str:
        system = """You are a content writer. Generate well-structured HTML content based on the prompt.
Use appropriate heading tags, paragraphs, and lists. Do NOT wrap in markdown fences."""
        user = prompt
        if context:
            user = f"Context:\n{context}\n\nRequest:\n{prompt}"
        return await _chat(system, user)

    async def improve_content(self, content: str, instruction: str) -> str:
        user = f"Instruction: {instruction}\n\nContent to improve:\n{content}"
        return await _chat(self.SYSTEM_EDITOR, user)

    async def rewrite_content(self, content: str, style: str = "professional") -> str:
        user = f"Rewrite the following content in a {style} style. Return HTML only.\n\n{content}"
        return await _chat(self.SYSTEM_EDITOR, user)

    async def summarize_content(self, content: str, max_length: int = 200) -> str:
        system = "Summarize the content concisely in plain text. Max words: " + str(max_length)
        return await _chat(system, content)

    async def suggest_title(self, content: str) -> str:
        system = "Suggest one concise, catchy title for the following page content. Return only the title text, nothing else."
        return await _chat(system, content)

    async def inline_edit(self, selected_html: str, instruction: str, full_page_html: Optional[str] = None) -> str:
        """AI inline edit: rewrite the selected text according to the instruction.
        
        This is the main method for the right-click "Enhance with AI" and sidebar
        prompt features. It receives the selected HTML fragment and the user's
        instruction, and returns the replacement HTML.
        """
        ctx = ""
        if full_page_html:
            ctx = f"\n\nFull page context (for reference only — edit ONLY the selected fragment):\n{full_page_html[:3000]}"
        user = f"Instruction: {instruction}\n\nSelected text to edit:\n{selected_html}{ctx}"
        return await _chat(self.SYSTEM_EDITOR, user)

    # ── Work-Item AI Features ────────────────────────────────────

    SYSTEM_WORK_ITEM = """You are an expert Agile coach and product manager.
You help teams write clear, actionable work items following industry best practices.
Return ONLY the requested content in plain text or structured format as specified.
Do NOT wrap in markdown code fences unless explicitly asked."""

    async def write_story(self, title: str, context: str = "", item_type: str = "story") -> dict:
        """Generate a full user story / work item body from a title.
        
        Returns dict with: description, acceptance_criteria, definition_of_done, story_points_suggestion.
        """
        system = self.SYSTEM_WORK_ITEM + """
When writing a user story, output a valid JSON object with exactly these keys:
- "description": A clear description in "As a [role], I want [goal], so that [benefit]" format
- "acceptance_criteria": A string with Given/When/Then acceptance criteria (multiple scenarios separated by newlines)
- "definition_of_done": A JSON array of strings representing DoD checklist items
- "story_points_suggestion": An integer (1, 2, 3, 5, 8, 13) based on estimated complexity
Return ONLY the JSON, no markdown fences, no extra text."""

        user = f"Item type: {item_type}\nTitle: {title}"
        if context:
            user += f"\nContext: {context}"

        raw = await _chat(system, user)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {
                "description": raw,
                "acceptance_criteria": "",
                "definition_of_done": [],
                "story_points_suggestion": 3,
            }

    async def generate_acceptance_criteria(self, title: str, description: str = "") -> str:
        """Generate acceptance criteria in Given/When/Then format."""
        system = self.SYSTEM_WORK_ITEM + """
Generate acceptance criteria in Given/When/Then format. 
Write 3-5 scenarios covering the main flow, edge cases, and error handling.
Return plain text, each scenario on its own line."""

        user = f"Title: {title}"
        if description:
            user += f"\nDescription: {description}"
        return await _chat(system, user)

    async def decompose_item(self, title: str, description: str = "",
                              item_type: str = "epic",
                              target_child_type: str = "feature") -> list:
        """Decompose a large work item into smaller child items.
        
        Returns a list of dicts with: title, description, story_points_suggestion.
        """
        system = self.SYSTEM_WORK_ITEM + f"""
Decompose the given {item_type} into 3-8 child {target_child_type} items.
Return a valid JSON array where each element has:
- "title": Short, actionable title
- "description": 1-2 sentence description
- "story_points_suggestion": Integer estimate (1,2,3,5,8,13)
Return ONLY the JSON array, no markdown fences."""

        user = f"{item_type.title()}: {title}"
        if description:
            user += f"\nDescription: {description}"

        raw = await _chat(system, user)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return [{"title": f"Sub-item for: {title}", "description": raw, "story_points_suggestion": 3}]

    async def validate_hierarchy(self, items_json: str) -> dict:
        """Validate a hierarchy of work items for completeness and consistency.
        
        Returns dict with: valid (bool), issues (list of strings), suggestions (list of strings).
        """
        system = self.SYSTEM_WORK_ITEM + """
Analyze the given work item hierarchy for common Agile anti-patterns:
- Orphan items without clear parent linkage
- Epics that are too large (>40 story points)
- Stories without acceptance criteria
- Missing levels in the hierarchy
- Unbalanced trees (one branch much larger than others)

Return a valid JSON object with:
- "valid": boolean (true if no critical issues)
- "issues": array of strings describing problems found
- "suggestions": array of strings with improvement recommendations
Return ONLY the JSON, no markdown fences."""

        return json.loads(await _chat(system, f"Hierarchy:\n{items_json}"))

    async def suggest_improvements(self, title: str, description: str = "",
                                     item_type: str = "story") -> dict:
        """Suggest improvements for an existing work item.
        
        Returns dict with: improved_title, improved_description, suggestions.
        """
        system = self.SYSTEM_WORK_ITEM + """
Review the work item and suggest improvements.
Return a valid JSON object with:
- "improved_title": A clearer, more actionable title
- "improved_description": An improved description
- "suggestions": Array of strings with specific improvement tips
Return ONLY the JSON, no markdown fences."""

        user = f"Type: {item_type}\nTitle: {title}"
        if description:
            user += f"\nDescription: {description}"

        raw = await _chat(system, user)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {
                "improved_title": title,
                "improved_description": raw,
                "suggestions": [],
            }
