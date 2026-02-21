"""
MiniAdapter Base Class

ローカル LLM とのインターフェース基底クラス。
Retry・Cache・メタデータ管理を統一化。
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time


class BaseLLMAdapter(ABC):
    """LLM アダプタ基底クラス"""
    
    def __init__(
        self,
        model: str,
        max_retries: int = 3,
        cache_dir: Optional[Path] = None,
        enable_cache: bool = True,
        timeout: int = 30,
    ):
        """
        Args:
            model: モデル名（例：qwen2.5-coder:1.5b）
            max_retries: 最大リトライ回数
            cache_dir: キャッシュディレクトリ
            enable_cache: キャッシング有効フラグ
            timeout: タイムアウト秒数
        """
        self.model = model
        self.max_retries = max_retries
        self.enable_cache = enable_cache
        self.timeout = timeout
        self.cache_dir = cache_dir or Path(".nostall/mini_cache")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        self.stats = {
            "total_calls": 0,
            "cache_hits": 0,
            "retries": 0,
            "errors": 0,
            "avg_latency_ms": 0.0,
        }

    @abstractmethod
    def _call(self, prompt: str, **kwargs) -> str:
        """
        実装側で実現する推論メソッド。
        
        Args:
            prompt: プロンプト
            
        Returns:
            生成テキスト
        """
        pass

    def generate(
        self,
        prompt: str,
        mode: str = "auto",
        **kwargs
    ) -> Dict[str, Any]:
        """
        推論実行（リトライ・キャッシュ機能付き）
        
        Args:
            prompt: プロンプト
            mode: 推論モード (code/write/analyze/auto)
            
        Returns:
            {
                "text": str,
                "model": str,
                "mode": str,
                "cached": bool,
                "latency_ms": float,
                "meta": Dict,
                "drift": float (0-1, 低いほど安定)
            }
        """
        start_time = time.monotonic()
        self.stats["total_calls"] += 1
        
        # キャッシュ確認
        cached_result = self._get_from_cache(prompt) if self.enable_cache else None
        if cached_result:
            self.stats["cache_hits"] += 1
            latency_ms = (time.monotonic() - start_time) * 1000
            cached_result["latency_ms"] = latency_ms
            return cached_result
        
        # リトライロジック
        last_error = None
        for attempt in range(self.max_retries):
            try:
                text = self._call(prompt, mode=mode, **kwargs)
                
                # 成功時：結果をキャッシュ
                latency_ms = (time.monotonic() - start_time) * 1000
                result = {
                    "text": text,
                    "model": self.model,
                    "mode": mode,
                    "cached": False,
                    "latency_ms": latency_ms,
                    "meta": self._get_meta(),
                    "drift": self._estimate_drift(text),
                    "attempt": attempt + 1,
                }
                
                if self.enable_cache:
                    self._save_to_cache(prompt, result)
                
                return result
            
            except Exception as e:
                last_error = str(e)
                if attempt < self.max_retries - 1:
                    self.stats["retries"] += 1
                    wait_time = 2 ** attempt  # exponential backoff
                    time.sleep(min(wait_time, 10))
                continue
        
        # 全リトライ失敗
        self.stats["errors"] += 1
        latency_ms = (time.monotonic() - start_time) * 1000
        return {
            "text": "",
            "model": self.model,
            "mode": mode,
            "cached": False,
            "latency_ms": latency_ms,
            "meta": self._get_meta(),
            "drift": 1.0,
            "error": last_error,
            "attempt": self.max_retries,
        }

    def _get_from_cache(self, prompt: str) -> Optional[Dict[str, Any]]:
        """キャッシュから取得"""
        cache_key = self._hash_prompt(prompt)
        cache_file = self.cache_dir / f"{cache_key}.json"
        
        if cache_file.exists():
            try:
                with open(cache_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    # キャッシュ有効期限: 1時間
                    cached_at = datetime.fromisoformat(data["cached_at"])
                    age_hours = (datetime.now(timezone.utc) - cached_at).total_seconds() / 3600
                    if age_hours < 1:
                        data["cached"] = True
                        return data
            except Exception:
                pass
        
        return None

    def _save_to_cache(self, prompt: str, result: Dict[str, Any]) -> None:
        """キャッシュに保存"""
        cache_key = self._hash_prompt(prompt)
        cache_file = self.cache_dir / f"{cache_key}.json"
        
        try:
            result["cached_at"] = datetime.now(timezone.utc).isoformat()
            result["prompt_hash"] = cache_key
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _hash_prompt(self, prompt: str) -> str:
        """プロンプトをハッシュ化"""
        return hashlib.sha256(prompt.encode()).hexdigest()[:16]

    def _estimate_drift(self, text: str) -> float:
        """
        出力の drift 推定（0-1、低いほど安定）
        
        簡易実装：
        - 出力が空 → 1.0（最悪）
        - 出力が短い → 高い（不安定）
        - エラーテキスト含む → 高い
        """
        if not text or len(text) == 0:
            return 1.0
        
        score = 0.0
        
        # 短さペナルティ
        if len(text) < 50:
            score += 0.3
        
        # エラーキーワード
        error_keywords = ["error", "failed", "exception", "undefined", "null"]
        if any(kw.lower() in text.lower() for kw in error_keywords):
            score += 0.4
        
        # 不完全な終わり
        if text.rstrip()[-1] not in ".!?」）}]」":
            score += 0.2
        
        return min(score, 1.0)

    def _get_meta(self) -> Dict[str, Any]:
        """メタデータ取得"""
        return {
            "model": self.model,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "stats": self.stats.copy(),
        }

    def get_stats(self) -> Dict[str, Any]:
        """統計情報取得"""
        return {
            "model": self.model,
            "total_calls": self.stats["total_calls"],
            "cache_hits": self.stats["cache_hits"],
            "cache_hit_rate": (
                self.stats["cache_hits"] / self.stats["total_calls"]
                if self.stats["total_calls"] > 0
                else 0.0
            ),
            "retries": self.stats["retries"],
            "errors": self.stats["errors"],
            "error_rate": (
                self.stats["errors"] / self.stats["total_calls"]
                if self.stats["total_calls"] > 0
                else 0.0
            ),
        }

    def reset_stats(self) -> None:
        """統計情報リセット"""
        self.stats = {
            "total_calls": 0,
            "cache_hits": 0,
            "retries": 0,
            "errors": 0,
            "avg_latency_ms": 0.0,
        }
