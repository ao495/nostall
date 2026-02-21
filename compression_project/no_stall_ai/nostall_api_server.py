"""
Nostall API Server - OpenAI-compatible endpoint for Continue IDE.
Bridges Continue IDE requests to nostall_local_engine via handshake protocol.
"""
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse
import threading

BASE_DIR = Path(__file__).resolve().parent / ".nostall"
HANDSHAKE_FILE = BASE_DIR / "handshake_request.json"
RESPONSE_FILE = BASE_DIR / "response.json"
DEFAULT_TIMEOUT_SEC = 25
INITIAL_POLL_INTERVAL_SEC = 0.1
MAX_POLL_INTERVAL_SEC = 0.5

def ensure_directories():
    BASE_DIR.mkdir(exist_ok=True)
    for f in [HANDSHAKE_FILE, RESPONSE_FILE]:
        if not f.exists():
            f.write_text("{}")

def write_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w') as f:
        json.dump(data, f, indent=2)

def read_json(path: Path) -> dict:
    try:
        with open(path, 'r') as f:
            return json.load(f)
    except:
        return {}

class NostallHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # Suppress default logging

    def do_POST(self):
        """Handle POST requests."""
        path = urlparse(self.path).path
        
        # OpenAI-compatible chat completions endpoint
        if path == "/v1/chat/completions":
            self.handle_chat_completions()
        else:
            self.send_error(404, "Not Found")
    
    def do_GET(self):
        """Handle GET requests for health check."""
        if self.path in ["/health", "/v1/models"]:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            if self.path == "/health":
                self.wfile.write(json.dumps({"status": "ok"}).encode())
            else:
                self.wfile.write(json.dumps({
                    "object": "list",
                    "data": [{"id": "nostall-local", "object": "model"}]
                }).encode())
        else:
            self.send_error(404, "Not Found")

    def handle_chat_completions(self):
        """Process chat completions request."""
        try:
            print("[API] chat request received")
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length).decode('utf-8')
            request_data = json.loads(body)
            stream_requested = bool(request_data.get("stream", False))
            if stream_requested:
                print("[WARN] Stream requested but unsupported. Returning non-stream JSON.")
            
            # Extract prompt from messages
            messages = request_data.get('messages', [])
            prompt = ""
            for msg in messages:
                if msg.get('role') == 'user':
                    prompt = msg.get('content', '')
                    break
            
            if not prompt:
                self.send_json_response(400, {"error": "No user message found"})
                return
            
            # Create handshake request
            request_id = str(uuid.uuid4())
            handshake = {
                "request_id": request_id,
                "prompt": prompt,
                "preferred_model": request_data.get('model', 'qwen2.5-coder:1.5b-instruct'),
                "stream_requested": stream_requested,
                "timeout_seconds": request_data.get("timeout_seconds", DEFAULT_TIMEOUT_SEC),
                "timestamp": time.time()
            }
            write_json(HANDSHAKE_FILE, handshake)
            print(f"[API] handshake written request_id={request_id[:8]}")
            
            # Wait for response from nostall_local_engine
            timeout_sec = request_data.get("timeout_seconds", DEFAULT_TIMEOUT_SEC)
            response_data = self.wait_for_response(request_id, timeout=timeout_sec)
            
            if response_data and response_data.get("status") in ("completed", "cloud_fallback"):
                print(f"[API] engine response received status={response_data.get('status')}")
                # Format as OpenAI ChatCompletion
                completion = {
                    "id": f"nostall-{request_id[:8]}",
                    "object": "chat.completion",
                    "created": int(time.time()),
                    "model": response_data.get("model", "nostall-local"),
                    "choices": [{
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": response_data.get("response", "")
                        },
                        "finish_reason": "stop"
                    }],
                    "usage": {
                        "prompt_tokens": len(prompt.split()),
                        "completion_tokens": len(response_data.get("response", "").split()),
                        "total_tokens": len(prompt.split()) + len(response_data.get("response", "").split())
                    }
                }
                self.send_json_response(200, completion)
            else:
                print("[API] engine response timeout or invalid payload")
                error_msg = response_data.get("error") if response_data else f"Engine timeout ({timeout_sec}s)"
                self.send_json_response(500, {
                    "error": {"message": error_msg, "type": "server_error"}
                })
        except json.JSONDecodeError:
            self.send_json_response(400, {"error": "Invalid JSON"})
        except Exception as e:
            self.send_json_response(500, {"error": str(e)})

    def wait_for_response(self, request_id: str, timeout: int = 60) -> dict:
        """Wait for nostall_local_engine to process request."""
        start = time.time()
        poll_interval = INITIAL_POLL_INTERVAL_SEC
        while time.time() - start < timeout:
            try:
                response = read_json(RESPONSE_FILE)
                if response.get("request_id") == request_id:
                    print(f"[API] matched response request_id={request_id[:8]}")
                    return response
            except:
                pass
            time.sleep(poll_interval)
            poll_interval = min(MAX_POLL_INTERVAL_SEC, poll_interval * 1.5)
        return None

    def send_json_response(self, status_code: int, data: dict):
        """Send JSON response with appropriate headers."""
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode('utf-8'))

def run_server(port: int = 8000):
    """Start the API server."""
    ensure_directories()
    server_address = ('127.0.0.1', port)
    httpd = HTTPServer(server_address, NostallHandler)
    print(f"[OK] Nostall API Server started on http://127.0.0.1:{port}")
    print("[OK] Available endpoints:")
    print("     - POST http://127.0.0.1:8000/v1/chat/completions (OpenAI-compatible)")
    print("     - GET http://127.0.0.1:8000/health")
    print("     - GET http://127.0.0.1:8000/v1/models")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[OK] Server stopped")
        httpd.server_close()

if __name__ == "__main__":
    run_server()
