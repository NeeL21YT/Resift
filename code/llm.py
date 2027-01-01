"""LLM client for Gemini and Groq with best-to-weakest model fallback.

    from llm import complete
    result = complete("You check resumes.", "Resume: ...", json_mode=True)
    result.data, result.provider, result.model, result.attempts
"""
import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

import requests


def _load_env():
    env_file = Path(__file__).with_name(".env")
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


_load_env()

PROVIDERS = {
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "key_env": "GEMINI_API_KEY",
        "models_env": "GEMINI_MODELS",
        # Best first. All listed with a free tier when checked on 01/01/2027.
        "models": [
            "gemini-helium",
            "gemini-4-hydrogen",
            "gemini-3.8-flash",
            "gemini-3.6-flash",
            "gemini-3.5-flash-lite",
            "gemini-3.1-flash-lite",
        ],
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "key_env": "GROQ_API_KEY",
        "models_env": "GROQ_MODELS",
        "models": [
            "openai/gpt-oss-120b",
            "qwen/qwen3.8-27b",  # preview model, may be withdrawn at short notice
            "openai/gpt-oss-20b",
        ],
    },
}

TIMEOUT_SECONDS = 45
REST_AFTER_TIMEOUT = 600
RATE_LIMIT_WAIT = 65  # seconds one request may wait, in total, for rate limits to clear
RATE_LIMIT_ROUNDS = 3  # waits per request; free tiers also count requests per day
_blocked_until = {}  # (provider, model) -> time when it may be tried again


class LLMError(Exception):
    def __init__(self, message, attempts):
        super().__init__(message)
        self.attempts = attempts


@dataclass
class Result:
    text: str
    data: object
    provider: str
    model: str
    attempts: list = field(default_factory=list)


def provider_order():
    raw = os.getenv("PROVIDER_ORDER", "gemini,groq")
    return [p.strip() for p in raw.split(",") if p.strip() in PROVIDERS]


def model_chain(provider):
    config = PROVIDERS[provider]
    override = os.getenv(config["models_env"], "")
    models = [m.strip() for m in override.split(",") if m.strip()]
    return models or config["models"]


def _parse_json(text):
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    return json.loads(cleaned)


def call_model(provider, model, system, user, json_mode):
    """One request to one model. Returns the raw HTTP response."""
    config = PROVIDERS[provider]
    if json_mode:
        system = system + "\nReply with a single valid JSON object and nothing else."
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    return requests.post(
        config["base_url"] + "/chat/completions",
        headers={"Authorization": "Bearer " + os.environ[config["key_env"]]},
        json=body,
        timeout=TIMEOUT_SECONDS,
    )


def _retry_after(response, default=60):
    try:
        return float(response.headers.get("retry-after", default))
    except ValueError:
        return default


def complete(system, user, json_mode=False, validate=None):
    """Try each model from best to weakest until one gives a usable answer.

    validate: optional function taking the parsed data (or text). Return False
    to reject an answer and move to the next model.
    """
    candidates = [
        (p, m)
        for p in provider_order()
        if os.getenv(PROVIDERS[p]["key_env"])
        for m in model_chain(p)
    ]
    if not candidates:
        raise LLMError("No API key found. Set GEMINI_API_KEY or GROQ_API_KEY.", [])

    now = time.time()
    ready = [c for c in candidates if _blocked_until.get(c, 0) <= now]
    resting = [c for c in candidates if c not in ready]

    attempts = []
    bad_providers = set()
    order, waited = ready + resting, 0

    for round_number in range(RATE_LIMIT_ROUNDS + 1):
        limited = {}  # (provider, model) -> when it said it can be tried again

        for provider, model in order:
            if provider in bad_providers:
                continue

            def failed(reason):
                attempts.append({"provider": provider, "model": model, "error": reason})

            try:
                response = call_model(provider, model, system, user, json_mode)
            except requests.RequestException as exc:
                failed(type(exc).__name__)
                if isinstance(exc, requests.Timeout):
                    # Try the others first for a while, so one silent model is not waited on every call.
                    _blocked_until[(provider, model)] = time.time() + REST_AFTER_TIMEOUT
                continue

            status = response.status_code
            if status != 200:
                detail = response.text[:300]
                failed(f"HTTP {status}: {detail}")
                if status == 401 or (status == 400 and "api key" in detail.lower()):
                    bad_providers.add(provider)  # the key is wrong, skip this provider
                elif status == 429:
                    limited[(provider, model)] = time.time() + _retry_after(response)
                    _blocked_until[(provider, model)] = limited[(provider, model)]
                elif status in (403, 404):
                    _blocked_until[(provider, model)] = time.time() + 3600
                continue

            try:
                text = response.json()["choices"][0]["message"]["content"]
                text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
                if not text:
                    raise ValueError("empty answer")
                data = _parse_json(text) if json_mode else text
                if validate and not validate(data):
                    raise ValueError("answer failed validation")
            except (KeyError, IndexError, TypeError, ValueError) as exc:
                failed(f"bad answer: {exc}")
                continue

            attempts.append({"provider": provider, "model": model, "error": None})
            return Result(text, data, provider, model, attempts)

        # Nothing answered. A per-minute limit clears soon, so wait for it; a daily one does not.
        limited = {c: until for c, until in limited.items() if c[0] not in bad_providers}
        if not limited or round_number == RATE_LIMIT_ROUNDS:
            break
        pause = max(5, min(limited.values()) - time.time() + 1)
        if waited + pause > RATE_LIMIT_WAIT:
            break
        time.sleep(pause)
        waited += pause
        order = [c for c in candidates if c in limited]

    reason = "The free models are rate limited. Wait a minute and try again." if limited else "See .attempts for the reasons."
    raise LLMError("Every model failed. " + reason, attempts)
