"""
Minimal Flask server to handle nostall-local requests
"""
from flask import Flask, request, jsonify
from datetime import datetime, timezone
import json
import uuid
import time
import sys
from pathlib import Path

# Add project to path
sys.path.insert(0, str(Path.cwd()))

app = Flask(__name__)

# Import the local model function
try:
    from nostall_local_engine import call_local_model
    print("[OK] nostall_local_engine imported")
except ImportError as e:
    print(f"[ERROR] Cannot import: {e}")
    call_local_model = None

@app.route('/api/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        "status": "ok",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }), 200

@app.route('/v1/chat/completions', methods=['POST'])
def chat_completions():
    """OpenAI-compatible chat completion"""
    try:
        data = request.get_json()
        
        if not data or 'messages' not in data:
            return jsonify({"error": "missing messages"}), 400
        
        model = data.get('model', 'qwen2.5-coder:1.5b-instruct')
        messages = data.get('messages', [])
        timeout_sec = data.get('timeout_seconds', 60)
        
        # Convert messages to prompt
        prompt = "\n".join(f"{msg.get('role', 'user')}: {msg.get('content', '')}" for msg in messages)
        
        print(f"[API] chat_completions: model={model}, messages={len(messages)}")
        
        response_text = ""
        error_text = None
        
        try:
            # Call local model
            if call_local_model:
                response_text = call_local_model(
                    model=model,
                    prompt=prompt,
                    timeout=timeout_sec
                )
                print(f"[API] Got response: {len(response_text)} chars")
            else:
                error_text = "Local model not available"
                
        except Exception as e:
            error_text = f"Model error: {str(e)}"
            print(f"[API] Error: {error_text}")
        
        # Build response
        completion_id = f"chatcmpl-{uuid.uuid4().hex[:24]}"
        finish_reason = "stop" if not error_text else "error"
        content = response_text if response_text else (error_text or "No response")
        
        response = {
            "id": completion_id,
            "object": "chat.completion",
            "created": int(time.time()),
            "model": model,
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": content
                    },
                    "finish_reason": finish_reason
                }
            ],
            "usage": {
                "prompt_tokens": len(prompt.split()),
                "completion_tokens": len(content.split()),
                "total_tokens": len(prompt.split()) + len(content.split())
            }
        }
        
        return jsonify(response), 200
        
    except Exception as e:
        print(f"[ERROR] {type(e).__name__}: {e}")
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    print("[INFO] Starting Flask API server on port 8000...")
    # Run with threading enabled for concurrent requests
    app.run(host='0.0.0.0', port=8000, debug=False, threaded=True)
