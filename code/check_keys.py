"""Send one tiny request to every model in both chains and report what works."""
import os

import requests

from llm import PROVIDERS, call_model, model_chain, provider_order

for provider in provider_order():
    key_env = PROVIDERS[provider]["key_env"]
    print(f"\n== {provider} ==")
    if not os.getenv(key_env):
        print(f"  skipped: {key_env} is not set")
        continue
    for model in model_chain(provider):
        try:
            response = call_model(provider, model, "You are a test.", 'Return {"ok": true}.', True)
            if response.status_code == 200:
                print(f"  OK    {model}")
            else:
                print(f"  FAIL  {model}: HTTP {response.status_code} {response.text[:150]}")
        except requests.RequestException as exc:
            print(f"  FAIL  {model}: {type(exc).__name__}")
