"""
SimpleNoStall API Server
Minimal FastAPI server that bridges UI to nostall-local engine
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import uvicorn
import json
from pathlib import Path
from datetime import datetime, timezone
from nostall_local_engine import call_local_model
import time

# Create FastAPI app
app = FastAPI(title="SimpleNoStall API", version="1.0.0")

# Request/Response models
class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    model: Optional[str] = "qwen2.5-coder:1.5b-instruct"
    messages: List[ChatMessage]
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = 512
    timeout_seconds: Optional[int] = 60

class ChatChoice(BaseModel):
    index: int
    message: ChatMessage
    finish_reason: str

class ChatUsage(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int

class ChatResponse(BaseModel):
    id: str
    object: str
    created: int
    model: str
    choices: List[ChatChoice]
    usage: ChatUsage

# Health check
@app.get("/api/health")
def health():
    return {"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()}

# Main chat completion endpoint
@app.post("/v1/chat/completions", response_model=ChatResponse)
def chat_completions(request: ChatRequest):
    """OpenAI-compatible chat completion endpoint"""
    import uuid
    import time as time_module
    
    try:
        # Convert messages to prompt
        input_text = "\n".join(
            f"{msg.role}: {msg.content}" for msg in request.messages
        )
        
        model_name = request.model or "qwen2.5-coder:1.5b-instruct"
        timeout_sec = request.timeout_seconds or 60
        
        print(f"[API] chat_completions: model={model_name}, messages={len(request.messages)}, timeout={timeout_sec}s")
        
        response_text = ""
        error_text = None
        
        try:
            # Call local model
            response_text = call_local_model(
                model=model_name,
                prompt=input_text,
                timeout=timeout_sec
            )
            
            if not isinstance(response_text, str):
                raise TypeError(f"Expected str, got {type(response_text).__name__}")
            
            if not response_text or response_text.strip() == "":
                print(f"[API] Warning: Empty response from model")
            else:
                print(f"[API] Got {len(response_text)} chars response")
                
        except Exception as model_error:
            error_text = f"Model error: {str(model_error)}"
            print(f"[API] Model error: {error_text}")
            response_text = ""
        
        # Build response
        completion_id = f"chatcmpl-{uuid.uuid4().hex[:24]}"
        created_timestamp = int(time_module.time())
        finish_reason = "stop" if not error_text else "error"
        final_content = response_text if response_text else (error_text or "No response")
        
        result = ChatResponse(
            id=completion_id,
            object="chat.completion",
            created=created_timestamp,
            model=model_name,
            choices=[
                ChatChoice(
                    index=0,
                    message=ChatMessage(
                        role="assistant",
                        content=final_content
                    ),
                    finish_reason=finish_reason
                )
            ],
            usage=ChatUsage(
                prompt_tokens=len(input_text.split()) if input_text else 0,
                completion_tokens=len(final_content.split()) if final_content else 0,
                total_tokens=(len(input_text.split()) if input_text else 0) + (len(final_content.split()) if final_content else 0)
            )
        )
        
        print(f"[API] Returning response: {result.id} ({finish_reason})")
        return result
        
    except Exception as e:
        print(f"[API] Exception: {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        
        completion_id = f"chatcmpl-{uuid.uuid4().hex[:24]}"
        created_timestamp = int(time_module.time())
        
        return ChatResponse(
            id=completion_id,
            object="chat.completion",
            created=created_timestamp,
            model=request.model or "unknown",
            choices=[
                ChatChoice(
                    index=0,
                    message=ChatMessage(
                        role="assistant",
                        content=f"Error: {str(e)}"
                    ),
                    finish_reason="error"
                )
            ],
            usage=ChatUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0)
        )

if __name__ == "__main__":
    print("[SimpleNoStall API] Starting on http://0.0.0.0:8000")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
