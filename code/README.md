# Gemini + Groq with model fallback

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env      # then paste your keys into .env
python check_keys.py
```

Keys: Gemini from https://aistudio.google.com/apikey, Groq from https://console.groq.com/keys

## Order tried

Gemini: `gemini-helium`, `gemini-4-hydrogen`, `gemini-3.8-flash`, `gemini-3.6-flash`, `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`

Then Groq: `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`, `openai/gpt-oss-20b`

The ranking is a judgment based on model tier and release order, not a benchmark on this task.

## When it moves to the next model

| What happens | Behavior |
|---|---|
| Rate limit (429) | Next model, and rest this one for the time the API asks |
| Model missing or not allowed (403, 404) | Next model, and rest this one for an hour |
| Wrong API key | Skip that whole provider |
| Server error, timeout, other HTTP error | Next model |
| Empty or broken JSON, or your `validate` check fails | Next model |

## Use it

```python
from llm import complete

result = complete(system_prompt, resume_text, json_mode=True,
                  validate=lambda d: d.get("status") in {"supported", "unclear", "not_found"})

print(result.data)
print(result.provider, result.model)   # store this in the audit trail
print(result.attempts)                 # show this in the agent steps panel
```

## Before you use it

- Use made-up resumes only. Data sent on Gemini's free tier can be used to improve Google's products.
- Free limits differ by account. Check yours in each console.
- Model names change often. If `check_keys.py` shows failures, edit the chains in `.env`.
