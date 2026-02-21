"""Debug API server for Continue IDE testing"""
from fastapi import FastAPI
from fastapi.responses import JSONResponse
import json
import time
import uuid

app = FastAPI()

@app.get("/v1/models")
def list_models():
    """List available models"""
    print("[DEBUG] GET /v1/models called")
    return {
        "object": "list",
        "data": [
            {"id": "nostall", "object": "model", "owned_by": "nostall"},
            {"id": "qwen2.5-coder:1.5b-instruct", "object": "model", "owned_by": "nostall"}
        ]
    }

@app.post("/v1/chat/completions")
def chat_completions(request: dict):
    """OpenAI-compatible chat endpoint"""
    print(f"[DEBUG] POST /v1/chat/completions called")
    print(f"[DEBUG] Request: {json.dumps(request, ensure_ascii=False, indent=2)}")
    
    # Get the last message content
    messages = request.get("messages", [])
    if messages:
        last_msg = messages[-1].get("content", "test")
    else:
        last_msg = "test"
    
    # Call Ollama directly
    import requests
    try:
        print(f"[DEBUG] Calling Ollama model...")
        response = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": request.get("model", "qwen2.5-coder:1.5b-instruct"),
                "prompt": last_msg,
                "stream": False,
                "max_tokens": 512
            },
            timeout=30
        )
        response.raise_for_status()
        result = response.json()
        response_text = result.get("response", "No response")
        print(f"[DEBUG] Model response: {response_text[:100]}")
    except Exception as e:
        print(f"[DEBUG] Model call failed: {e}")
        response_text = f"Error: {str(e)}"
    
    # Build response
    result = {
        "id": f"chatcmpl-{uuid.uuid4().hex[:24]}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": request.get("model", "nostall"),
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": response_text
                },
                "finish_reason": "stop"
            }
        ],
        "usage": {
            "prompt_tokens": len(last_msg.split()),
            "completion_tokens": len(response_text.split()),
            "total_tokens": len(last_msg.split()) + len(response_text.split())
        }
    }
    
    print(f"[DEBUG] Sending response: {json.dumps(result, ensure_ascii=False)[:100]}")
    return result

if __name__ == "__main__":
    import uvicorn
    print("[DEBUG] Starting debug API server on 0.0.0.0:8000")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="debug")
