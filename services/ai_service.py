import json
import os
import urllib.error
import urllib.request
from typing import Optional


def get_ai_config() -> dict:
    """Read AI provider configuration from environment variables."""
    return {
        "provider": os.environ.get("AI_PROVIDER", "gemini").strip().lower(),
        "api_key": os.environ.get("AI_API_KEY", "").strip(),
        "model": os.environ.get("AI_MODEL", "gemini-2.0-flash").strip(),
        "base_url": os.environ.get("AI_BASE_URL", "").strip(),
    }


def generate_ai_response(system_prompt: str, user_prompt: str, context_data: dict) -> Optional[str]:
    """
    Call the configured AI provider using environment-stored API keys.
    Returns None gracefully if no API key is configured or if the API call fails,
    allowing the caller to use the built-in live-DB & rule-based assistant.
    """
    cfg = get_ai_config()
    api_key = cfg["api_key"]
    if not api_key:
        return None

    # Only pass the minimum necessary grounded context
    grounded_prompt = (
        f"{system_prompt}\n\n"
        f"Verified Database Context (do not invent any numbers outside this):\n"
        f"{json.dumps(context_data, default=str)}\n\n"
        f"User Question: {user_prompt}"
    )

    try:
        if cfg["provider"] == "gemini":
            model = cfg["model"] or "gemini-2.0-flash"
            url = (
                cfg["base_url"]
                or f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            )
            payload = {
                "contents": [{"parts": [{"text": grounded_prompt}]}],
                "generationConfig": {"temperature": 0.2, "maxOutputTokens": 450},
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                candidates = data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts and parts[0].get("text"):
                        return parts[0]["text"].strip()

        elif cfg["provider"] == "openai":
            url = cfg["base_url"] or "https://api.openai.com/v1/chat/completions"
            model = cfg["model"] or "gpt-4o-mini"
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": f"Context:\n{json.dumps(context_data, default=str)}\n\nQuestion: {user_prompt}",
                    },
                ],
                "temperature": 0.2,
                "max_tokens": 450,
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                choices = data.get("choices", [])
                if choices:
                    content = choices[0].get("message", {}).get("content")
                    if content:
                        return content.strip()
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
        return None

    return None
