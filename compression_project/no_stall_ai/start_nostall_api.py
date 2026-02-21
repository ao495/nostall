#!/usr/bin/env python3
"""
Nostall Local API Server - Minimal implementation
Provides OpenAI-compatible /v1/chat/completions endpoint
Uses nostall_local_engine backend
"""
import json
import sys
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
import threading
import time
from datetime import datetime, timezone
import uuid
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='[%(name)s] %(message)s')
logger = logging.getLogger("NoStallAPI")

# Add project to path
sys.path.insert(0, str(Path.cwd()))

# Import nostall engine
try:
    from nostall_local_engine import call_local_model, append_engine_log
    logger.info("Imported nostall_local_engine")
except ImportError as e:
    logger.error(f"Cannot import nostall_local_engine: {e}")
    call_local_model = None

class NoStallAPIHandler(BaseHTTPRequestHandler):
    """HTTP handler for Nostall API"""
    
    def do_GET(self):
        if self.path == '/api/health' or self.path == '/v1/health':
            self.send_json(200, {"status": "ok"})
        else:
            self.send_json(404, {"error": "Not found"})
    
    def do_POST(self):
        """Handle POST /v1/chat/completions"""
        if self.path != '/v1/chat/completions':
            self.send_json(404, {"error": "Not found"})
            return
        
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length)
            request = json.loads(body.decode('utf-8'))
        except Exception as e:
            logger.error(f"Invalid request: {e}")
            self.send_json(400, {"error": "Invalid JSON"})
            return
        
        # Process request
        try:
            response = self._handle_chat_completion(request)
            self.send_json(200, response)
        except Exception as e:
            logger.error(f"Request failed: {e}", exc_info=True)
            self.send_json(500, {"error": str(e)})
    
    def _handle_chat_completion(self, request):
        """Handle chat completion request"""
        model = request.get('model', 'qwen2.5-coder:1.5b-instruct')
        messages = request.get('messages', [])
        timeout_sec = request.get('timeout_seconds', 60)
        
        # Build prompt
        prompt = "\n".join(
            f"{m.get('role', 'user')}: {m.get('content', '')}"
            for m in messages
        )
        
        logger.info(f"chat_completions: model={model}, messages={len(messages)}, timeout={timeout_sec}s")
        
        # Call model
        content = ""
        finish_reason = "stop"
        
        try:
            if not call_local_model:
                raise RuntimeError("Model function not available")
            
            content = call_local_model(model=model, prompt=prompt, timeout=timeout_sec)
            logger.info(f"Model returned {len(content)} chars")
            
        except Exception as e:
            logger.error(f"Model error: {e}")
            content = f"Error: {str(e)}"
            finish_reason = "error"
        
        # Build OpenAI-compatible response
        return {
            "id": f"chatcmpl-{uuid.uuid4().hex[:24]}",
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
    
    def send_json(self, status, data):
        """Send JSON response"""
        response = json.dumps(data)
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', len(response))
        self.end_headers()
        self.wfile.write(response.encode())
    
    def log_message(self, format, *args):
        """Override logging"""
        logger.info(format % args if args else format)

def run_server(port=8000):
    """Run the API server"""
    server = HTTPServer(('0.0.0.0', port), NoStallAPIHandler)
    logger.info(f"Starting Nostall API Server on port {port}")
    
    # Run in thread so we can keep process alive
    def serve():
        server.serve_forever()
    
    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        server.shutdown()

if __name__ == '__main__':
    run_server()
