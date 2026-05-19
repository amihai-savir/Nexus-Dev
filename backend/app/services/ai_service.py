"""AI Assistant service using Dell IT AIA GenAI API with SSO authentication.

Uses aia_auth package for SSO token generation and OpenAI-compatible client
pointing to Dell's AIA gateway (https://aia.gateway.dell.com/genai/dev/v1).
"""
import os
import io
import re
import json
import logging
import asyncio
import uuid
import zipfile
import functools
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

import certifi
import httpx
import requests
from openai import OpenAI

logger = logging.getLogger("nexusops.ai")

# ── Python 3.13 cgi compatibility ────────────────────────────────
try:
    import cgi  # noqa: F401
except ImportError:
    try:
        import legacy_cgi as cgi
        import sys
        sys.modules['cgi'] = cgi
    except ImportError:
        pass

# ── aia_auth SSO import ──────────────────────────────────────────
try:
    from aia_auth import auth as aia_auth
    AIA_AUTH_AVAILABLE = True
except ImportError:
    AIA_AUTH_AVAILABLE = False
    logger.warning("aia_auth not installed — AI features will use mock mode")


# ── SSO Auth Provider (httpx.Auth) ───────────────────────────────
class SSOAuthProvider(httpx.Auth):
    """Generate a fresh SSO bearer token on every request."""

    def __init__(self):
        self.aia_auth_available = AIA_AUTH_AVAILABLE
        self.correlation_id = os.urandom(16).hex()

    def auth_flow(self, request):
        if not self.aia_auth_available:
            token = "mock_token_aia_auth_not_available"
        else:
            try:
                access_token = aia_auth.sso()
                token = access_token.token
                logger.info(f"[SSO] Fresh token generated (expires: {getattr(access_token, 'exp', 'unknown')})")
            except Exception as e:
                logger.error(f"SSO token generation failed: {e}")
                raise
        request.headers["Authorization"] = f"Bearer {token}"
        request.headers["Content-Type"] = "application/json"
        request.headers["accept"] = "*/*"
        request.headers["x-correlation-id"] = self.correlation_id
        yield request


# ── Dell Certificate Helper ──────────────────────────────────────
def _update_certifi_with_dell_certs():
    """Download Dell root/issuing CAs and append to certifi bundle."""
    url = "https://pki.dell.com//Dell%20Technologies%20PKI%202018%20B64_PEM.zip"
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        cert_path = certifi.where()
        with zipfile.ZipFile(io.BytesIO(resp.content)) as z:
            root = z.read("Dell Technologies Root Certificate Authority 2018.pem").decode()
            issuing = z.read("Dell Technologies Issuing CA 101_new.pem").decode()
        with open(cert_path, "a") as f:
            f.write("\n" + root + "\n" + issuing + "\n")
        logger.info("Dell certificates added to certifi bundle")
    except Exception as e:
        logger.warning(f"Could not update certifi with Dell certs: {e}")


# ── Module-level client initialisation ───────────────────────────
_client: Optional[OpenAI] = None
_llm_available = False

AIA_BASE_URL = os.getenv(
    "AIA_BASE_URL", "https://aia.gateway.dell.com/genai/dev/v1"
)
AIA_MODEL = os.getenv("AIA_MODEL", "gpt-oss-20b")
AIA_REASONING = os.getenv("AIA_REASONING_EFFORT", "low")
USE_SSO = os.getenv("USE_SSO", "true").lower() == "true"


# Thread pool for running sync OpenAI calls off the event loop
_executor = ThreadPoolExecutor(max_workers=4)
LLM_TIMEOUT = 45  # seconds – max time for a single LLM call
HTTP_TIMEOUT = 30  # seconds – httpx connect + read timeout


def _init_llm_client():
    """Lazy-initialise the Dell GenAI OpenAI-compatible client."""
    global _client, _llm_available  # noqa: PLW0603
    if _client is not None:
        return
    try:
        _update_certifi_with_dell_certs()
        auth = SSOAuthProvider()
        http_client = httpx.Client(
            auth=auth,
            verify=certifi.where(),
            timeout=httpx.Timeout(HTTP_TIMEOUT, connect=10),
        )
        _client = OpenAI(
            base_url=AIA_BASE_URL,
            http_client=http_client,
            api_key="",  # managed by SSOAuthProvider
        )
        _llm_available = True
        logger.info(f"Dell AIA LLM client ready — model={AIA_MODEL}")
    except Exception as e:
        logger.error(f"Failed to init AIA LLM client: {e}")
        _client = None
        _llm_available = False


# ── Rate-limit retry helper ──────────────────────────────────────
MAX_RETRIES = 5
INITIAL_DELAY = 5
MAX_DELAY = 60


def _sync_chat(system: str, user: str) -> str:
    """Synchronous LLM call — runs in thread pool to avoid blocking event loop."""
    completion = _client.chat.completions.create(
        model=AIA_MODEL,
        extra_body={"reasoning_effort": AIA_REASONING},
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        stream=False,
    )
    content = completion.choices[0].message.content
    return (content or "").strip()


async def _chat(system: str, user: str, retry: int = 0) -> str:
    """Send a chat completion request with timeout + exponential-backoff retry."""
    _init_llm_client()
    if not _llm_available or _client is None:
        logger.warning("LLM unavailable — returning mock response")
        return _mock_response(user)

    try:
        loop = asyncio.get_event_loop()
        result = await asyncio.wait_for(
            loop.run_in_executor(_executor, functools.partial(_sync_chat, system, user)),
            timeout=LLM_TIMEOUT,
        )
        return result
    except asyncio.TimeoutError:
        logger.warning(f"LLM call timed out after {LLM_TIMEOUT}s — falling back to mock")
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


def _mock_response(user_prompt: str) -> str:
    """Fallback when aia_auth / Dell API not available."""
    lower = user_prompt.lower()

    # Work-item AI mocks
    if "item type:" in lower and "title:" in lower:
        title = user_prompt.split("Title:")[-1].strip().split("\n")[0]
        return json.dumps({
            "description": f"As a user, I want to {title.lower()}, so that the system is improved.",
            "acceptance_criteria": f"Given the system is running\nWhen I {title.lower()}\nThen the expected outcome occurs",
            "definition_of_done": ["Code reviewed", "Unit tests pass", "Documentation updated"],
            "story_points_suggestion": 5,
        })
    if "decompose" in lower:
        title = user_prompt.split(":")[-1].strip().split("\n")[0]
        return json.dumps([
            {"title": f"Research for {title}", "description": "Investigate options and document findings.", "story_points_suggestion": 3},
            {"title": f"Implement core {title}", "description": "Build the main functionality.", "story_points_suggestion": 5},
            {"title": f"Test {title}", "description": "Write tests and verify behavior.", "story_points_suggestion": 3},
            {"title": f"Document {title}", "description": "Update docs and runbooks.", "story_points_suggestion": 2},
        ])
    if "acceptance criteria" in lower or "given" in lower:
        return ("Given the system is in default state\nWhen the user performs the action\nThen the expected result is observed\n\n"
                "Given an edge case scenario\nWhen unexpected input is provided\nThen the system handles it gracefully")
    if "hierarchy" in lower and "analyze" in lower:
        return json.dumps({"valid": True, "issues": [], "suggestions": ["Consider adding acceptance criteria to all stories."]})
    if "review the work item" in lower or "suggest improvements" in lower:
        title = user_prompt.split("Title:")[-1].strip().split("\n")[0] if "Title:" in user_prompt else "Untitled"
        return json.dumps({
            "improved_title": f"[Improved] {title}",
            "improved_description": f"Improved description for: {title}",
            "suggestions": ["Add acceptance criteria", "Break down into smaller tasks", "Define clear done criteria"],
        })

    # Document editor mocks
    if "enhance" in lower or "improve" in lower:
        return "<p><em>(AI-enhanced placeholder)</em> The selected content has been polished for clarity and flow.</p>"
    if "rewrite" in lower:
        return "<p><em>(AI-rewritten placeholder)</em> Content rewritten in the requested style.</p>"
    if "summarize" in lower or "summary" in lower:
        return "This is a placeholder summary of the provided content."
    if "title" in lower:
        return "Suggested Title Placeholder"
    return "<p><em>(AI placeholder)</em> This is a mock response. Configure aia_auth for real AI.</p>"


# ── Public AI Service ────────────────────────────────────────────
class AIService:
    """Content AI service backed by Dell IT AIA GenAI."""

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
