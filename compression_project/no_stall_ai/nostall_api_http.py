"""
Nostall Local API - minimal HTTP server
Handles /v1/chat/completions requests via nostall_local_engine handshake protocol
"""
from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import threading
import sys
from pathlib import Path
import time
from datetime import datetime, timezone
import uuid

# Add project to path
sys.path.insert(0, str(Path.cwd()))

try:
    from nostall_local_engine import call_local_model
except ImportError:
    print("ERROR: Cannot import nostall_local_engine")
    call_local_model = None

class NoStallHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        """Handle GET requests"""
        if self.path == '/api/health':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            response = {
                "status": "ok",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            self.wfile.write(json.dumps(response).encode())
        else:
            self.send_response(404)
            self.end_headers()
    
    def do_POST(self):
        """Handle POST requests"""
        if self.path == '/v1/chat/completions':
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length).decode('utf-8')
            
            try:
                data = json.loads(body)
            except:
                self.send_response(400)
                self.end_headers()
                return
            
            # Extract request data
            model = data.get('model', 'qwen2.5-coder:1.5b-instruct')
            messages = data.get('messages', [])
            timeout_sec = data.get('timeout_seconds', 60)
            
            # Convert to prompt
            prompt = "\n".join(f"{msg.get('role', 'user')}: {msg.get('content', '')}" for msg in messages)
            
            print(f"[HTTP] chat_completions: model={model}, messages={len(messages)}")
            
            # Call model
            response_text = ""
            error_text = None
            
            try:
                if call_local_model:
                    response_text = call_local_model(
                        model=model,
                        prompt=prompt,
                        timeout=timeout_sec
                    )
                    print(f"[HTTP] Model responded: {len(response_text)} chars")
                else:
                    error_text = "Local model not available"
            except Exception as e:
                error_text = str(e)
                print(f"[HTTP] Model error: {error_text}")
            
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
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())
        else:
            self.send_response(404)
            self.end_headers()
    
    def log_message(self, format, *args):
        """Override logging to be less verbose"""
        print(f"[HTTP] {format % args}")

def run_server():
    """Run the HTTP server"""
    server = HTTPServer(('0.0.0.0', 8000), NoStallHandler)
    print("[INFO] Nostall Local API Server started on http://0.0.0.0:8000")
    print("[INFO] Endpoints: /api/health, /v1/chat/completions")
    
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[INFO] Shutting down...")
        server.shutdown()

if __name__ == '__main__':
    run_server()
