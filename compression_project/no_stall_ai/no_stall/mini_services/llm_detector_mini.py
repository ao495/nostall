"""
llm_detector_mini.py
LLM自動検出Mini

システム内で使用可能なLLMを自動検出するMiniサービス
- ローカルLLM（Ollama、vLLM、LM Studio等）の検出
- APIエンドポイントの自動検出
- LLM性能の評価
- 最適化レコメンドの生成
"""

import requests
import socket
import time
from typing import Dict, List, Optional, Any
from datetime import datetime
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import logging

from ..mini_base import MiniBase

logger = logging.getLogger("llm_detector.mini")

app = FastAPI(title="LLM Detector Mini")


class LLMDetectionRequest(BaseModel):
    """LLM検出リクエスト"""
    scan_local: bool = True
    scan_ports: List[int] = None
    timeout: int = 2


class LLMInfo(BaseModel):
    """LLM情報"""
    name: str
    endpoint: str
    provider: str  # ollama, vllm, openai, anthropic, etc.
    status: str  # available, unavailable, unknown
    latency_ms: Optional[float] = None
    models: List[str] = []
    capabilities: Dict[str, Any] = {}


class LLMDetectorMini(MiniBase):
    """
    LLM自動検出Mini
    
    システム内で使用可能なLLMを自動検出
    """
    
    def __init__(
        self,
        mini_id: str = "llm_detector_001",
        hub_api_url: str = "http://127.0.0.1:8100",
        heartbeat_interval: int = 10,
    ):
        super().__init__(
            mini_id=mini_id,
            capabilities=["heartbeat", "detect", "scan"],
            heartbeat_interval=heartbeat_interval,
            hub_api_url=hub_api_url,
            skill="detection",
        )
        
        # よくあるLLMエンドポイント
        self.common_endpoints = [
            "http://127.0.0.1:11434",  # Ollama
            "http://127.0.0.1:8000",   # vLLM
            "http://127.0.0.1:1234",   # LM Studio
            "http://127.0.0.1:5000",   # カスタム
            "http://localhost:11434",
            "http://localhost:8000",
        ]
        
        # よくあるポート
        self.common_ports = [11434, 8000, 1234, 5000, 8080, 3000]
        
        logger.info("LLMDetectorMini initialized")
    
    def detect_llms(
        self,
        scan_local: bool = True,
        scan_ports: List[int] = None,
        timeout: int = 2,
    ) -> Dict[str, Any]:
        """
        LLMを検出
        
        Parameters
        ----------
        scan_local : bool
            ローカルエンドポイントをスキャンするか
        scan_ports : List[int], optional
            スキャンするポートリスト
        timeout : int
            タイムアウト（秒）
        
        Returns
        -------
        Dict[str, Any]
            検出結果
        """
        detected_llms = []
        
        if scan_local:
            # よくあるエンドポイントをチェック
            for endpoint in self.common_endpoints:
                llm_info = self._check_endpoint(endpoint, timeout)
                if llm_info:
                    detected_llms.append(llm_info)
            
            # ポートスキャン
            if scan_ports:
                ports_to_scan = scan_ports
            else:
                ports_to_scan = self.common_ports
            
            for port in ports_to_scan:
                endpoint = f"http://127.0.0.1:{port}"
                if endpoint not in self.common_endpoints:  # 重複チェック
                    llm_info = self._check_endpoint(endpoint, timeout)
                    if llm_info:
                        detected_llms.append(llm_info)
        
        # 重複を除去
        unique_llms = {}
        for llm in detected_llms:
            key = llm["endpoint"]
            if key not in unique_llms or llm["status"] == "available":
                unique_llms[key] = llm
        
        detected_llms = list(unique_llms.values())
        
        return {
            "detected_llms": detected_llms,
            "count": len(detected_llms),
            "available_count": sum(1 for llm in detected_llms if llm["status"] == "available"),
            "timestamp": datetime.now().isoformat(),
        }
    
    def _check_endpoint(self, endpoint: str, timeout: int = 2) -> Optional[Dict[str, Any]]:
        """エンドポイントをチェック"""
        try:
            # ポートが開いているかチェック
            url_parts = endpoint.replace("http://", "").replace("https://", "").split(":")
            host = url_parts[0]
            port = int(url_parts[1]) if len(url_parts) > 1 else 80
            
            # ポートチェック
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            result = sock.connect_ex((host, port))
            sock.close()
            
            if result != 0:
                return None  # ポートが閉じている
            
            # プロバイダーを判定
            provider = self._detect_provider(endpoint, timeout)
            
            if provider:
                # LLM情報を取得
                llm_info = self._get_llm_info(endpoint, provider, timeout)
                return llm_info
            
        except Exception as e:
            logger.debug(f"Failed to check endpoint {endpoint}: {e}")
        
        return None
    
    def _detect_provider(self, endpoint: str, timeout: int) -> Optional[str]:
        """プロバイダーを検出"""
        # Ollama
        try:
            response = requests.get(f"{endpoint}/api/tags", timeout=timeout)
            if response.status_code == 200:
                return "ollama"
        except:
            pass
        
        # vLLM (OpenAI互換)
        try:
            response = requests.get(f"{endpoint}/v1/models", timeout=timeout)
            if response.status_code == 200:
                return "vllm"
        except:
            pass
        
        # OpenAI互換API
        try:
            response = requests.get(f"{endpoint}/models", timeout=timeout)
            if response.status_code == 200:
                return "openai_compatible"
        except:
            pass
        
        # LM Studio
        try:
            response = requests.get(f"{endpoint}/v1/models", timeout=timeout)
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, dict) and "data" in data:
                    return "lm_studio"
        except:
            pass
        
        return None
    
    def _get_llm_info(self, endpoint: str, provider: str, timeout: int) -> Dict[str, Any]:
        """LLM情報を取得"""
        llm_info = {
            "endpoint": endpoint,
            "provider": provider,
            "status": "unknown",
            "latency_ms": None,
            "models": [],
            "capabilities": {},
        }
        
        start_time = time.time()
        
        try:
            if provider == "ollama":
                # Ollamaのモデルリストを取得
                response = requests.get(f"{endpoint}/api/tags", timeout=timeout)
                if response.status_code == 200:
                    data = response.json()
                    models = [model.get("name", "") for model in data.get("models", [])]
                    llm_info.update({
                        "name": f"Ollama ({endpoint})",
                        "status": "available",
                        "models": models,
                        "capabilities": {
                            "streaming": True,
                            "function_calling": False,
                            "vision": any("vision" in m.lower() or "llava" in m.lower() for m in models),
                        }
                    })
            
            elif provider in ["vllm", "openai_compatible", "lm_studio"]:
                # OpenAI互換API
                response = requests.get(f"{endpoint}/v1/models", timeout=timeout)
                if response.status_code == 200:
                    data = response.json()
                    if isinstance(data, dict) and "data" in data:
                        models = [model.get("id", "") for model in data["data"]]
                    else:
                        models = []
                    
                    provider_name = "vLLM" if provider == "vllm" else "LM Studio" if provider == "lm_studio" else "OpenAI Compatible"
                    llm_info.update({
                        "name": f"{provider_name} ({endpoint})",
                        "status": "available",
                        "models": models,
                        "capabilities": {
                            "streaming": True,
                            "function_calling": True,
                            "vision": any("vision" in m.lower() or "gpt-4" in m.lower() for m in models),
                        }
                    })
            
            # レイテンシを測定
            latency = (time.time() - start_time) * 1000
            llm_info["latency_ms"] = latency
            
        except Exception as e:
            logger.debug(f"Failed to get LLM info from {endpoint}: {e}")
            llm_info["status"] = "unavailable"
        
        return llm_info
    
    def test_llm_performance(self, endpoint: str, model: str = None, timeout: int = 10) -> Dict[str, Any]:
        """
        LLMのパフォーマンスをテスト
        
        Parameters
        ----------
        endpoint : str
            LLMエンドポイント
        model : str, optional
            モデル名
        timeout : int
            タイムアウト（秒）
        
        Returns
        -------
        Dict[str, Any]
            パフォーマンステスト結果
        """
        test_prompt = "Hello, this is a test. Please respond briefly."
        
        start_time = time.time()
        
        try:
            # プロバイダーを検出
            provider = self._detect_provider(endpoint, timeout)
            
            if provider == "ollama":
                # Ollama API
                payload = {
                    "model": model or "deepseek-chat",
                    "prompt": test_prompt,
                    "stream": False,
                }
                response = requests.post(f"{endpoint}/api/generate", json=payload, timeout=timeout)
                
            elif provider in ["vllm", "openai_compatible", "lm_studio"]:
                # OpenAI互換API
                payload = {
                    "model": model or "default",
                    "messages": [{"role": "user", "content": test_prompt}],
                    "max_tokens": 50,
                }
                response = requests.post(f"{endpoint}/v1/chat/completions", json=payload, timeout=timeout)
            
            else:
                return {
                    "status": "error",
                    "error": "Unknown provider",
                }
            
            if response.status_code == 200:
                latency = (time.time() - start_time) * 1000
                return {
                    "status": "ok",
                    "latency_ms": latency,
                    "provider": provider,
                    "response_length": len(response.text),
                }
            else:
                return {
                    "status": "error",
                    "error": f"HTTP {response.status_code}",
                }
        
        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
            }
    
    def execute_task(self, task: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """タスクを実行"""
        if task == "detect":
            result = self.detect_llms(
                scan_local=params.get("scan_local", True),
                scan_ports=params.get("scan_ports"),
                timeout=params.get("timeout", 2),
            )
            return {
                "status": "ok",
                "result": result,
            }
        elif task == "test":
            result = self.test_llm_performance(
                endpoint=params.get("endpoint"),
                model=params.get("model"),
                timeout=params.get("timeout", 10),
            )
            return {
                "status": "ok",
                "result": result,
            }
        else:
            return super().execute_task(task, params)


# FastAPIエンドポイント

@app.post("/api/detect")
async def detect_llms(request: LLMDetectionRequest):
    """LLMを検出"""
    detector = LLMDetectorMini()
    result = detector.detect_llms(
        scan_local=request.scan_local,
        scan_ports=request.scan_ports,
        timeout=request.timeout,
    )
    return result


@app.post("/api/test")
async def test_llm_performance(endpoint: str, model: str = None, timeout: int = 10):
    """LLMのパフォーマンスをテスト"""
    detector = LLMDetectorMini()
    result = detector.test_llm_performance(endpoint, model, timeout)
    return result


@app.get("/api/status")
async def get_status():
    """ステータスを取得"""
    return {
        "status": "ok",
        "mini_id": "llm_detector_001",
        "capabilities": ["detect", "test"],
    }












