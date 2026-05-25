"""Mock LLM provider — always available, returns canned responses for offline / demo use."""
import json
from typing import List, Dict
from app.services.llm_providers.base import BaseLLMProvider


class MockProvider(BaseLLMProvider):
    display_name = "Mock (Offline)"
    provider_key = "mock"
    config_fields: List[Dict] = []  # no config needed

    async def chat(self, system: str, user: str) -> str:
        return _mock_response(user)

    def is_available(self) -> bool:
        return True

    def get_model_name(self) -> str:
        return "mock"


def _mock_response(user_prompt: str) -> str:
    """Canned responses keyed off prompt content."""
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
    return "<p><em>(AI placeholder)</em> This is a mock response. Configure an LLM provider in Settings for real AI.</p>"
