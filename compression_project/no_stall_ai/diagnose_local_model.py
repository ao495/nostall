#!/usr/bin/env python
"""Diagnostic script for local model connectivity."""
import json
import os
from pathlib import Path

# Check OLLAMA_API_BASE
print("=" * 70)
print("[Diagnosis] Local Model Connectivity Check")
print("=" * 70)

OLLAMA_API_BASE = os.environ.get("OLLAMA_API_BASE", "http://localhost:11434")
print(f"\n[ENV] OLLAMA_API_BASE = {OLLAMA_API_BASE}")

OLLAMA_GENERATE_URL = f"{OLLAMA_API_BASE.rstrip('/')}/api/generate"
print(f"[URL] OLLAMA_GENERATE_URL = {OLLAMA_GENERATE_URL}")

# Try to reach Ollama API
print("\n[Network] Testing Ollama API connectivity...")
try:
    import requests
    resp = requests.get(f"{OLLAMA_API_BASE.rstrip('/')}/api/tags", timeout=5)
    if resp.status_code == 200:
        models = resp.json().get("models", [])
        print(f"[API] SUCCESS - Ollama is reachable")
        print(f"[API] Available models: {[m.get('name') for m in models]}")
    else:
        print(f"[API] ERROR - Status code {resp.status_code}")
except Exception as exc:
    print(f"[API] FAILED - {exc}")

# Try to call phi3
print("\n[Model] Testing phi3 locally...")
try:
    import requests
    payload = {
        "model": "phi3",
        "prompt": "2+2",
        "stream": False,
        "max_tokens": 50,
    }
    resp = requests.post(OLLAMA_GENERATE_URL, json=payload, timeout=10)
    if resp.status_code == 200:
        data = resp.json()
        response = data.get("response", "")
        print(f"[Model] SUCCESS - phi3 responded")
        print(f"[Model] Response: {repr(response[:100])}")
    else:
        print(f"[Model] ERROR - Status code {resp.status_code}")
        print(f"[Model] Response: {resp.text[:200]}")
except Exception as exc:
    print(f"[Model] FAILED - {exc}")

# Check selection_log
print("\n[Log] Checking selection_log.json...")
selection_log = Path(".nostall/selection_log.json")
if selection_log.exists():
    try:
        data = json.loads(selection_log.read_text(encoding="utf-8"))
        history = data.get("history", [])
        if history:
            latest = history[-1]
            print(f"[Log] Latest entry timestamp: {latest.get('timestamp')}")
            print(f"[Log] Ordered models: {latest.get('ordered_models')}")
            print(f"[Log] Selected model: {latest.get('selected_model')}")
            print(f"[Log] Findings:")
            for finding in latest.get("candidate_results", []):
                print(f"  - {finding.get('model')}: available={finding.get('available')} error={finding.get('error')}")
        else:
            print("[Log] No history entries found")
    except Exception as exc:
        print(f"[Log] Error reading: {exc}")
else:
    print("[Log] selection_log.json not found (may not have been called yet)")

print("\n" + "=" * 70)
print("[Summary] Check the findings above to diagnose local model issues")
print("=" * 70)
