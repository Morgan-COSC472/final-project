import json
import os
import urllib.error
import urllib.request

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"
TIMEOUT_SECONDS = 30


class OpenAIError(Exception):
    pass


def ask_json(system_prompt, user_prompt, *, api_key=None, base_url=None, model=None):
    api_key = api_key if api_key is not None else os.environ.get("OPENAI_API_KEY")
    base_url = (base_url or os.environ.get("OPENAI_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
    model = model or os.environ.get("OPENAI_MODEL") or DEFAULT_MODEL
    if not api_key:
        raise OpenAIError("OPENAI_API_KEY is not set")

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.2,
    }
    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as res:
            body = json.loads(res.read().decode())
    except urllib.error.HTTPError as e:
        raise OpenAIError(f"OpenAI returned HTTP {e.code}") from e
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        raise OpenAIError(f"OpenAI request failed: {e}") from e

    try:
        content = body["choices"][0]["message"]["content"]
        return json.loads(content)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as e:
        raise OpenAIError("OpenAI response was not valid JSON") from e
