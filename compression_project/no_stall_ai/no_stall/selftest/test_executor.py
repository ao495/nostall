"""
test_executor.py
SelfTest実行ロジック - クラスタ全体のテストを実行
"""
import asyncio
import httpx
from typing import Dict, Any, List, Optional
from datetime import datetime
import time


class TestExecutor:
    """SelfTest実行エンジン"""
    
    def __init__(self, commander_url: str = "http://127.0.0.1:8200", hub_url: str = "http://127.0.0.1:8100"):
        self.commander_url = commander_url
        self.hub_url = hub_url
        self.timeout = 30.0
    
    async def run_all_tests(self) -> Dict[str, Any]:
        """
        全テストを実行して結果を返す
        
        Returns
        -------
        Dict[str, Any]
            テスト結果
        """
        result = {
            "status": "ok",
            "commander": "unknown",
            "hub": "unknown",
            "clarify": {"ok": 0, "fail": 0},
            "commit": {"ok": 0, "fail": 0},
            "context_injection": "unknown",
            "multi_depth": "unknown",
            "drift_score": None,
            "warnings": [],
            "errors": [],
            "timestamp": datetime.now().isoformat()
        }
        
        # 1. Commanderテスト
        try:
            commander_result = await self.test_commander()
            result["commander"] = "ok" if commander_result else "fail"
            if not commander_result:
                result["errors"].append("Commander not responding")
                result["status"] = "error"
        except Exception as e:
            result["commander"] = "fail"
            result["errors"].append(f"Commander test failed: {e}")
            result["status"] = "error"
        
        # 1.5. Commander Logger チェック
        try:
            logger_check = await self.test_commander_logger()
            if logger_check["status"] == "ok":
                result["warnings"].append(f"[SelfTest] Commander logger: OK")
            else:
                result["warnings"].append(f"[SelfTest] Commander logger: {logger_check.get('message', 'unknown')}")
                if result["status"] == "ok":
                    result["status"] = "warning"
        except Exception as e:
            result["warnings"].append(f"[SelfTest] Commander logger check failed: {e}")
        
        # 2. Hubテスト
        try:
            hub_result = await self.test_hub()
            result["hub"] = "ok" if hub_result else "fail"
            if not hub_result:
                result["errors"].append("Hub not responding")
                result["status"] = "error"
        except Exception as e:
            result["hub"] = "fail"
            result["errors"].append(f"Hub test failed: {e}")
            result["status"] = "error"
        
        # 3. Mini群の取得
        minis = []
        if result["hub"] == "ok":
            try:
                minis = await self.get_minis_list()
            except Exception as e:
                result["warnings"].append(f"Failed to get minis list: {e}")
        
        # 4. Clarify Mini群テスト
        if minis:
            clarify_result = await self.test_clarify_all(minis)
            result["clarify"] = clarify_result
            if clarify_result["fail"] > 0:
                result["warnings"].append(f"{clarify_result['fail']} Clarify Mini(s) failed")
                if result["status"] == "ok":
                    result["status"] = "warning"
        
        # 5. Commit Mini群テスト
        if minis:
            commit_result = await self.test_commit_all(minis)
            result["commit"] = commit_result
            if commit_result["fail"] > 0:
                result["warnings"].append(f"{commit_result['fail']} Commit Mini(s) failed")
                if result["status"] == "ok":
                    result["status"] = "warning"
        
        # 6. Input Injection動作確認
        try:
            injection_result = await self.test_context_injection()
            result["context_injection"] = "ok" if injection_result else "fail"
            if not injection_result:
                result["warnings"].append("Context injection not working")
                if result["status"] == "ok":
                    result["status"] = "warning"
        except Exception as e:
            result["context_injection"] = "fail"
            result["warnings"].append(f"Context injection test failed: {e}")
            if result["status"] == "ok":
                result["status"] = "warning"
        
        # 7. Multi-depth Clarifyテスト
        try:
            depth_result = await self.test_multi_depth()
            result["multi_depth"] = depth_result["status"]
            if depth_result.get("drift_score") is not None:
                result["drift_score"] = depth_result["drift_score"]
            if depth_result["status"] != "ok":
                result["warnings"].extend(depth_result.get("warnings", []))
                if result["status"] == "ok":
                    result["status"] = "warning"
        except Exception as e:
            result["multi_depth"] = "fail"
            result["warnings"].append(f"Multi-depth test failed: {e}")
            if result["status"] == "ok":
                result["status"] = "warning"
        
        return result
    
    async def test_commander(self) -> bool:
        """Commanderの動作確認"""
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(f"{self.commander_url}/commander/health")
                return resp.status_code == 200
        except Exception:
            return False
    
    async def test_commander_logger(self) -> Dict[str, Any]:
        """
        Commander の logger をチェック
        
        Returns
        -------
        Dict[str, Any]
            {
                "status": "ok" | "warning" | "error",
                "message": str,
                "logger_exists": bool,
                "handlers_configured": bool,
                "level_ok": bool
            }
        """
        result = {
            "status": "unknown",
            "message": "",
            "logger_exists": False,
            "handlers_configured": False,
            "level_ok": False
        }
        
        try:
            # Commander モジュールをインポートして logger をチェック
            import sys
            import importlib
            
            # commander モジュールをインポート
            try:
                commander_module = importlib.import_module("no_stall_ai.no_stall.commander.commander")
                
                # logger が存在するかチェック
                if hasattr(commander_module, "logger"):
                    result["logger_exists"] = True
                    logger = commander_module.logger
                    
                    # handlers が設定されているかチェック
                    if logger.handlers:
                        result["handlers_configured"] = True
                    else:
                        result["status"] = "warning"
                        result["message"] = "logger.handlers not configured"
                    
                    # logging レベルが INFO 以上かチェック
                    import logging
                    if logger.level <= logging.INFO:
                        result["level_ok"] = True
                    else:
                        result["status"] = "warning"
                        result["message"] = f"logger level too high: {logger.level}"
                    
                    # すべてOKなら
                    if result["logger_exists"] and result["handlers_configured"] and result["level_ok"]:
                        result["status"] = "ok"
                        result["message"] = "OK"
                    elif result["status"] == "unknown":
                        result["status"] = "warning"
                        result["message"] = "logger partially configured"
                else:
                    result["status"] = "error"
                    result["message"] = "logger not found in commander module"
            except ImportError as e:
                result["status"] = "error"
                result["message"] = f"Failed to import commander module: {e}"
            except Exception as e:
                result["status"] = "error"
                result["message"] = f"Logger check failed: {e}"
        except Exception as e:
            result["status"] = "error"
            result["message"] = f"Unexpected error: {e}"
        
        return result
    
    async def test_hub(self) -> bool:
        """Hubの動作確認"""
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(f"{self.hub_url}/hub/minis/list")
                return resp.status_code == 200
        except Exception:
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await client.get(f"{self.hub_url}/api/minis/list")
                    return resp.status_code == 200
            except Exception:
                return False
    
    async def get_minis_list(self) -> List[Dict[str, Any]]:
        """Mini一覧を取得"""
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(f"{self.hub_url}/hub/minis/status")
                resp.raise_for_status()
                data = resp.json()
                
                minis = []
                for mini_id, mini_info in data.items():
                    if isinstance(mini_info, dict):
                        minis.append({
                            "mini_id": mini_id,
                            "role": mini_info.get("role", "unknown"),
                            "depth": mini_info.get("depth"),
                            "host": mini_info.get("host", "127.0.0.1"),
                            "port": mini_info.get("port", 0),
                            "metadata": mini_info.get("metadata", {})
                        })
                return minis
        except Exception:
            return []
    
    async def test_clarify_all(self, minis: List[Dict[str, Any]]) -> Dict[str, int]:
        """全Clarify Miniをテスト"""
        clarify_minis = [m for m in minis if m.get("role") == "clarify"]
        ok_count = 0
        fail_count = 0
        
        for mini in clarify_minis:
            try:
                host = mini.get("host", "127.0.0.1")
                port = mini.get("port", 0)
                if port == 0:
                    continue
                
                endpoints = mini.get("metadata", {}).get("endpoints", {})
                clarify_url = endpoints.get("clarify") or f"http://{host}:{port}/clarify"
                
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(
                        clarify_url,
                        json={"text": "テスト", "operation": "summarize"}
                    )
                    if resp.status_code == 200:
                        ok_count += 1
                    else:
                        fail_count += 1
            except Exception:
                fail_count += 1
        
        return {"ok": ok_count, "fail": fail_count}
    
    async def test_commit_all(self, minis: List[Dict[str, Any]]) -> Dict[str, int]:
        """全Commit Miniをテスト"""
        commit_minis = [m for m in minis if m.get("role") == "commit"]
        ok_count = 0
        fail_count = 0
        
        for mini in commit_minis:
            try:
                host = mini.get("host", "127.0.0.1")
                port = mini.get("port", 0)
                if port == 0:
                    continue
                
                endpoints = mini.get("metadata", {}).get("endpoints", {})
                commit_url = endpoints.get("commit") or f"http://{host}:{port}/commit"
                
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(
                        commit_url,
                        json={"text": "テスト", "operation": "summarize"}
                    )
                    if resp.status_code == 200:
                        ok_count += 1
                    else:
                        fail_count += 1
            except Exception:
                fail_count += 1
        
        return {"ok": ok_count, "fail": fail_count}
    
    async def test_context_injection(self) -> bool:
        """Input Injection動作確認"""
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    f"{self.commander_url}/commander/run",
                    json={
                        "text": "テスト用のテキストです",
                        "operation": "summarize"
                    },
                    headers={"Content-Type": "application/json; charset=utf-8"}
                )
                if resp.status_code == 200:
                    # UTF-8 エンコーディングを明示的に指定
                    resp.encoding = "utf-8"
                    data = resp.json()
                    # drift_scoreが存在するか確認
                    return "context_drift_score" in data or "drift_score" in str(data)
                return False
        except Exception:
            return False
    
    async def test_multi_depth(self) -> Dict[str, Any]:
        """Multi-depth Clarifyテスト"""
        result = {
            "status": "ok",
            "drift_score": None,
            "warnings": []
        }
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    f"{self.commander_url}/commander/run",
                    json={
                        "text": "これさ、もっと分かりやすくスッキリした形に直したいんだけど、要点を一度整理してほしい",
                        "operation": "summarize"
                    },
                    headers={"Content-Type": "application/json; charset=utf-8"}
                )
                if resp.status_code == 200:
                    # UTF-8 エンコーディングを明示的に指定
                    resp.encoding = "utf-8"
                    data = resp.json()
                    
                    # 文字化け検出: 日本語が正しく表示されているかチェック
                    text_content = str(data)
                    # UTF-8 → cp932 変換事故の典型的なパターンを検出
                    garbled_patterns = ["ã", "ã", "ã", "ã", "ã", "ã", "ã", "ã"]
                    if any(pattern in text_content for pattern in garbled_patterns):
                        result["warnings"].append("[SelfTest] 文字化けが検出されました（UTF-8エンコーディングの問題の可能性）")
                        if result["status"] == "ok":
                            result["status"] = "warning"
                    
                    # drift_scoreを取得
                    if "context_drift_score" in data:
                        result["drift_score"] = data["context_drift_score"]
                    elif "drift_score" in data:
                        result["drift_score"] = data["drift_score"]
                    
                    # 深度チェック（ログから確認する必要があるが、ここでは簡易的に）
                    # 実際の実装では、pipeline_metrics.jsonlを読み込む
                    
                    return result
                else:
                    result["status"] = "fail"
                    result["warnings"].append("Commander run failed")
        except Exception as e:
            result["status"] = "fail"
            result["warnings"].append(f"Multi-depth test error: {e}")
        
        return result

