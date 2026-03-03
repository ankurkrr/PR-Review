import json
import logging
import google.generativeai as genai
from app.config import settings

logger = logging.getLogger(__name__)

if settings.GEMINI_API_KEY:
    genai.configure(api_key=settings.GEMINI_API_KEY)
    model = genai.GenerativeModel('gemini-2.5-flash')
else:
    model = None

async def review_patch_with_ai(filename: str, patch: str) -> list[dict]:
    """
    Sends the file patch to Gemini Flash and enforces a structured JSON response.
    Returns a list of comments:
    [{"line": 23, "severity": "MEDIUM", "comment": "..."}]
    """
    if not model:
        logger.warning("Gemini API key not configured. Skipping AI review.")
        return []

    # Fast short circuit if patch is too large to avoid extreme latency or costs
    if len(patch.split('\n')) > 1500:
        logger.warning(f"Patch for {filename} is too large (>1500 lines). Skipping AI review.")
        return []

    prompt = f"""
SYSTEM:
You are a senior Python code reviewer.
Analyze the following code diff for file `{filename}`.

Focus on:
- Logic errors
- Unhandled edge cases
- Performance concerns
- Security risks
- Code smells

Return STRICT JSON only matching this schema:
{{
  "issues": [
    {{
      "line": <integer>,
      "severity": "LOW|MEDIUM|HIGH",
      "comment": "<string content>"
    }}
  ]
}}

Only comment on lines which are prefixed with `+` (added or modified lines) in the diff.
If there are no issues, return: {{ "issues": [] }}

Diff:
{patch}
"""

    try:
        response = model.generate_content(
            prompt,
            generation_config=genai.types.GenerationConfig(response_mime_type="application/json")
        )
        parsed = json.loads(response.text)
        return parsed.get("issues", [])
    except Exception as e:
        logger.error(f"AI review failed for {filename}: {e}")
        return []
