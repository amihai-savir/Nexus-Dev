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
import zipfile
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

    def auth_flow(self, request):
        if not self.aia_auth_available:
            token = "mock_token_aia_auth_not_available"
        else:
            try:
                access_token = aia_auth.sso()
                token = access_token.token
            except Exception as e:
                logger.error(f"SSO token generation failed: {e}")
                raise
        request.headers["Authorization"] = f"Bearer {token}"
        request.headers["Content-Type"] = "application/json"
        request.headers["accept"] = "*/*"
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


def _init_llm_client():
    """Lazy-initialise the Dell GenAI OpenAI-compatible client."""
    global _client, _llm_available  # noqa: PLW0603
    if _client is not None:
        return
    try:
        _update_certifi_with_dell_certs()
        auth = SSOAuthProvider()
        http_client = httpx.Client(auth=auth, verify=certifi.where())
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


async def _chat(system: str, user: str, retry: int = 0) -> str:
    """Send a chat completion request with exponential-backoff retry."""
    _init_llm_client()
    if not _llm_available or _client is None:
        logger.warning("LLM unavailable — returning mock response")
        return _mock_response(user)

    try:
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
    except Exception as e:
        err = str(e)
        is_rate = any(k in err.lower() for k in ["429", "rate limit", "too many requests", "throttle"])
        if is_rate and retry < MAX_RETRIES:
            delay = min(INITIAL_DELAY * (2 ** retry), MAX_DELAY)
            logger.warning(f"Rate-limited — waiting {delay}s (attempt {retry+1}/{MAX_RETRIES})")
            await asyncio.sleep(delay)
            return await _chat(system, user, retry + 1)
        logger.error(f"LLM error: {e}")
        raise


def _mock_response(user_prompt: str) -> str:
    """Fallback when aia_auth / Dell API not available."""
    # Return a lightly enhanced version of the input for dev/demo
    if "enhance" in user_prompt.lower() or "improve" in user_prompt.lower():
        return "<p><em>(AI-enhanced placeholder)</em> The selected content has been polished for clarity and flow.</p>"
    if "rewrite" in user_prompt.lower():
        return "<p><em>(AI-rewritten placeholder)</em> Content rewritten in the requested style.</p>"
    if "summarize" in user_prompt.lower() or "summary" in user_prompt.lower():
        return "This is a placeholder summary of the provided content."
    if "title" in user_prompt.lower():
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
