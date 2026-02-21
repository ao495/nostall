#!/usr/bin/env python3
"""
Nostall API Bridge - Routes Continue IDE requests to available backends
Supports Ollama (local) with Claude/GPT fallback
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))

from flask import Flask, request, jsonify
from datetime import datetime, timezone
import json
import uuid
import time
import requests

app = Flask(__name__)

# Configuration
OLLAMA_API = os.getenv("OLLAMA_API_BASE", "http://localhost:11434/api")
CLAUDE_API_KEY = os.getenv("CLAUDE_API_KEY")
GPT_API_KEY = os.getenv("OPENAI_API_KEY", os.getenv("GPT_API_KEY"))

def call_ollama(model: str, prompt: str, timeout: int = 30) -> tuple[str, bool]:
    """Call Ollama local model. Returns (response, success)"""
    try:
        resp = requests.post(
            f"{OLLAMA_API}/generate",
            json={"model": model, "prompt": prompt, "stream": False},
            timeout=timeout
        )
        resp.raise_for_status()
        return resp.json().get("response", ""), True
    except Exception as e:
        print(f"[Ollama] Error: {e}")
        return "", False

def call_claude(prompt: str) -> tuple[str, bool]:
    """Call Claude API as fallback"""
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=CLAUDE_API_KEY)
        message = client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}]
        )
        return message.content[0].text, True
    except Exception as e:
        print(f"[Claude] Error: {e}")
        return "", False

def call_gpt(prompt: str) -> tuple[str, bool]:
    """Call GPT API as fallback"""
    try:
        import openai
        openai.api_key = GPT_API_KEY
        response = openai.ChatCompletion.create(
            model="gpt-4",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1024
        )
        return response.choices[0].message.content, True
    except Exception as e:
        print(f"[GPT] Error: {e}")
        return "", False

@app.route('/api/health', methods=['GET'])
@app.route('/v1/health', methods=['GET'])
def health():
    """Health check"""
    return jsonify({"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()})

@app.route('/v1/chat/completions', methods=['POST'])
def chat_completions():
    """OpenAI-compatible chat completion endpoint"""
    try:
        data = request.get_json()
        model = data.get('model', 'qwen2.5-coder:1.5b-instruct')
        messages = data.get('messages', [])
        timeout_sec = data.get('timeout_seconds', 30)
        
        # Build prompt
        prompt = "\n".join(f"{m.get('role', 'user')}: {m.get('content', '')}" for m in messages)
        
        print(f"[API] Request: model={model}, messages={len(messages)}")
        
        # Try Ollama first
        response_text, success = call_ollama(model, prompt, timeout_sec)
        backend_used = "ollama"
        
        # Fallback to Claude if Ollama fails
        if not success and CLAUDE_API_KEY:
            print("[API] Ollama failed, trying Claude...")
            response_text, success = call_claude(prompt)
            backend_used = "claude"
        
        # Fallback to GPT if Claude fails
        if not success and GPT_API_KEY:
            print("[API] Claude failed, trying GPT...")
            response_text, success = call_gpt(prompt)
            backend_used = "gpt"
        
        # Build response
        if not success:
            response_text = "Error: All backends failed. Check API keys or Ollama status."
        
        return jsonify({
            "id": f"chatcmpl-{uuid.uuid4().hex[:24]}",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": f"{model}/{backend_used}",
            "choices": [{
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": response_text
                },
                "finish_reason": "stop" if success else "error"
            }],
            "usage": {
                "prompt_tokens": len(prompt.split()),
                "completion_tokens": len(response_text.split()),
                "total_tokens": len(prompt.split()) + len(response_text.split())
            }
        }), 200
        
    except Exception as e:
        print(f"[API] Error: {e}")
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    print("[Nostall Bridge] Starting on http://0.0.0.0:8000")
    print(f"[Config] Ollama: {OLLAMA_API}")
    print(f"[Config] Claude API Key configured: {bool(CLAUDE_API_KEY)}")
    print(f"[Config] GPT API Key configured: {bool(GPT_API_KEY)}")
    app.run(host='0.0.0.0', port=8000, debug=False, threaded=True)
