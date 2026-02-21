#!/usr/bin/env python
"""
Diagnostic tool for NoStall API Server connection issues.

This script checks:
1. If Ollama service is running
2. If API Server is running
3. Connection from API Server to Ollama
4. Test chat completion request
"""

import sys
import os
import json
import time
from pathlib import Path
from typing import Tuple, Dict, Any

try:
    import requests
except ImportError:
    print("ERROR: requests module not found. Please install: pip install requests")
    sys.exit(1)


OLLAMA_API_BASE = os.environ.get("OLLAMA_API_BASE", "http://localhost:11434/api")
API_SERVER_URL = os.environ.get("API_SERVER_URL", "http://localhost:8000")


def check_ollama_service() -> Tuple[bool, str]:
    """Check if Ollama service is responding."""
    print("\n" + "=" * 60)
    print("1. Checking Ollama Service")
    print("=" * 60)
    
    try:
        print(f"   📡 Connecting to Ollama at {OLLAMA_API_BASE}...")
        response = requests.get(
            f"{OLLAMA_API_BASE}/tags",
            timeout=5
        )
        response.raise_for_status()
        models = response.json().get("models", [])
        print(f"   ✅ Ollama is running!")
        print(f"   📦 Available models: {len(models)}")
        for model in models[:5]:
            print(f"      - {model.get('name', 'unknown')}")
        if len(models) > 5:
            print(f"      ... and {len(models) - 5} more")
        return True, "Ollama service is responding"
    except requests.exceptions.ConnectionError as e:
        print(f"   ❌ Connection refused: {str(e)}")
        print(f"   💡 Make sure Ollama is installed and running:")
        print(f"      - Windows: Run 'ollama serve' in a terminal")
        print(f"      - Or ensure Ollama service is started")
        return False, f"Cannot connect to Ollama at {OLLAMA_API_BASE}"
    except requests.exceptions.Timeout as e:
        print(f"   ❌ Connection timeout: {str(e)}")
        return False, "Ollama connection timed out (takes too long to respond)"
    except Exception as e:
        print(f"   ❌ Error: {type(e).__name__}: {str(e)}")
        return False, f"Unexpected error: {str(e)}"


def check_api_server() -> Tuple[bool, str]:
    """Check if API Server is responding."""
    print("\n" + "=" * 60)
    print("2. Checking API Server")
    print("=" * 60)
    
    try:
        print(f"   📡 Connecting to API Server at {API_SERVER_URL}...")
        response = requests.get(
            f"{API_SERVER_URL}/",
            timeout=5
        )
        response.raise_for_status()
        data = response.json()
        print(f"   ✅ API Server is running!")
        print(f"   📝 Version: {data.get('version', 'unknown')}")
        print(f"   📋 Endpoints available: {len(data.get('endpoints', {}))}")
        return True, "API Server is responding"
    except requests.exceptions.ConnectionError as e:
        print(f"   ⚠️  API Server not responding: {str(e)}")
        print(f"   💡 Start API Server with:")
        print(f"      python api_server.py")
        return False, f"Cannot connect to API Server at {API_SERVER_URL}"
    except Exception as e:
        print(f"   ⚠️  Error: {type(e).__name__}: {str(e)}")
        return False, f"API Server error: {str(e)}"


def check_model_availability() -> Tuple[bool, str]:
    """Check if a model is available and responsive."""
    print("\n" + "=" * 60)
    print("3. Checking Model Availability")
    print("=" * 60)
    
    test_models = [
        "qwen2.5-coder:1.5b-instruct",
        "qwen2.5:7b",
        "phi3:3.8b",
        "llama2:7b",
        "gemma:7b"
    ]
    
    for model in test_models:
        try:
            print(f"   🧪 Testing {model}...")
            payload = {
                "model": model,
                "prompt": "ping",
                "stream": False,
                "max_tokens": 10,
            }
            start_time = time.time()
            response = requests.post(
                f"{OLLAMA_API_BASE}/generate",
                json=payload,
                timeout=10
            )
            elapsed = time.time() - start_time
            
            if response.status_code == 200:
                print(f"      ✅ {model} is available (responded in {elapsed:.1f}s)")
                return True, f"Model {model} is available"
            else:
                print(f"      ⚠️  {model} returned status {response.status_code}")
        except requests.exceptions.Timeout:
            print(f"      ⏱️  {model} timeout (> 10s)")
        except requests.exceptions.ConnectionError:
            print(f"      ❌ {model} connection error")
        except Exception as e:
            print(f"      ❌ {model} error: {type(e).__name__}")
    
    print("\n   💡 If no models are available:")
    print("      1. Pull a model: ollama pull qwen2.5-coder:1.5b-instruct")
    print("      2. Ensure there's enough disk space and memory")
    return False, "No models available"


def test_api_completion() -> Tuple[bool, str]:
    """Test a chat completion request."""
    print("\n" + "=" * 60)
    print("4. Testing Chat Completion")
    print("=" * 60)
    
    try:
        print(f"   🧪 Sending test request to {API_SERVER_URL}/v1/chat/completions...")
        payload = {
            "model": "qwen2.5-coder:1.5b-instruct",
            "messages": [
                {
                    "role": "user",
                    "content": "Hello, how are you?"
                }
            ],
            "timeout_seconds": 30
        }
        
        start_time = time.time()
        response = requests.post(
            f"{API_SERVER_URL}/v1/chat/completions",
            json=payload,
            timeout=35
        )
        elapsed = time.time() - start_time
        
        response.raise_for_status()
        data = response.json()
        
        choice = data.get("choices", [{}])[0]
        message = choice.get("message", {})
        content = message.get("content", "")
        
        if "[Connection error:" in content:
            print(f"   ❌ Ollama connection failed")
            print(f"      Response: {content}")
            return False, "Ollama not reachable from API Server"
        elif "[Error:" in content:
            print(f"   ⚠️  Model error")
            print(f"      Response: {content}")
            return False, f"Model error: {content}"
        else:
            print(f"   ✅ Chat completion successful!")
            print(f"      Response (first 100 chars): {content[:100]}...")
            print(f"      Elapsed time: {elapsed:.1f}s")
            return True, "Chat completion working"
    except requests.exceptions.Timeout:
        print(f"   ⏱️  Request timeout after 35s")
        return False, "API request timeout"
    except requests.exceptions.ConnectionError as e:
        print(f"   ❌ Cannot reach API Server: {str(e)}")
        return False, "Cannot reach API Server"
    except Exception as e:
        print(f"   ❌ Error: {type(e).__name__}: {str(e)}")
        return False, f"Unexpected error: {str(e)}"


def print_summary(results: Dict[str, Tuple[bool, str]]) -> None:
    """Print diagnostic summary."""
    print("\n" + "=" * 60)
    print("5. Summary")
    print("=" * 60)
    
    for test_name, (success, message) in results.items():
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"   {status}: {test_name}")
        print(f"           {message}")
    
    print("\n" + "=" * 60)
    print("6. Troubleshooting Steps")
    print("=" * 60)
    
    if not results.get("Ollama Service", (False,))[0]:
        print("""
   ❌ Ollama is not running:
      1. Download Ollama from https://ollama.ai
      2. Install and run: ollama serve
      3. In another terminal, pull a model: ollama pull qwen2.5-coder:1.5b-instruct
      4. Rerun this diagnostic script
        """)
    
    if not results.get("Model Availability", (False,))[0]:
        print("""
   ❌ No models available in Ollama:
      1. List available models: ollama list
      2. If empty, pull a model: ollama pull qwen2.5-coder:1.5b-instruct
      3. Wait for download to complete (can take several minutes)
      4. Rerun this diagnostic script
        """)
    
    if not results.get("API Server", (False,))[0]:
        print("""
   ❌ API Server is not running:
      1. In terminal, navigate to: c:\\Users\\kuron\\Desktop\\gemini_test\\compression_project\\no_stall_ai
      2. Run: python api_server.py
      3. Should see: "NoStall API Server を起動します..."
      4. Rerun this diagnostic script in another terminal
        """)
    
    all_pass = all(success for success, _ in results.values())
    if all_pass:
        print("\n   ✅ All systems operational! The error should be resolved.")
    else:
        print("\n   ⚠️  Some checks failed. Fix the issues above and try again.")


def main() -> int:
    """Run all diagnostic checks."""
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║     NoStall API Server Connection Diagnostic Tool              ║")
    print("╚" + "=" * 58 + "╝")
    
    results = {}
    
    # Check Ollama
    success, message = check_ollama_service()
    results["Ollama Service"] = (success, message)
    
    # Check API Server
    success, message = check_api_server()
    results["API Server"] = (success, message)
    
    # If Ollama is running, check models
    if results["Ollama Service"][0]:
        success, message = check_model_availability()
        results["Model Availability"] = (success, message)
    
    # If both Ollama and API are running, test completion
    if results["Ollama Service"][0] and results["API Server"][0]:
        success, message = test_api_completion()
        results["Chat Completion"] = (success, message)
    
    # Print summary
    print_summary(results)
    
    # Return success code only if all critical checks pass
    return 0 if results["Ollama Service"][0] and results["API Server"][0] else 1


if __name__ == "__main__":
    sys.exit(main())
