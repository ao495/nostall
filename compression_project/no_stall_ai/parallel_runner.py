"""
Parallel LLM Runner

複数モデルの並列推論・評価。
NoStall の Meta-Policy 用データ構造。
"""

import asyncio
from typing import Dict, List, Any, Optional
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from mini_adapters import get_adapter_by_name


class ParallelLLMRunner:
    """複数アダプタの並列推論実行"""
    
    def __init__(
        self,
        adapters: Optional[List[str]] = None,
        max_workers: int = 3,
    ):
        """
        Args:
            adapters: アダプタ名リスト (QwenAdapter / LlamaAdapter / DeepSeekAdapter)
            max_workers: 並列ワーカー数
        """
        self.adapters = adapters or ["QwenAdapter", "LlamaAdapter", "DeepSeekAdapter"]
        self.max_workers = min(max_workers, len(self.adapters))
        self.executor = ThreadPoolExecutor(max_workers=self.max_workers)

    def run_parallel(
        self,
        prompt: str,
        mode: str = "auto",
        timeout: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        複数モデルで並列推論実行
        
        Args:
            prompt: プロンプト
            mode: 推論モード
            timeout: タイムアウト秒数
            
        Returns:
            {
                "results": [
                    {
                        "adapter": "QwenAdapter",
                        "output": "...",
                        "latency_ms": 1000,
                        "drift": 0.2,
                        "status": "completed",
                    },
                    ...
                ],
                "meta_selection": {
                    "best_by_drift": "QwenAdapter",
                    "consensus": "...",
                    "disagreement_level": 0.3,
                },
                "timestamp": "...",
            }
        """
        results = []
        futures = {}
        
        # 並列実行スケジュール
        for adapter_name in self.adapters:
            try:
                future = self.executor.submit(
                    self._run_single,
                    adapter_name,
                    prompt,
                    mode,
                    timeout,
                )
                futures[adapter_name] = future
            except Exception as e:
                results.append({
                    "adapter": adapter_name,
                    "output": "",
                    "error": str(e),
                    "status": "failed",
                })
        
        # 結果収集
        for adapter_name, future in futures.items():
            try:
                result = future.result(timeout=timeout or 60)
                results.append(result)
            except Exception as e:
                results.append({
                    "adapter": adapter_name,
                    "output": "",
                    "error": str(e),
                    "status": "timeout",
                })
        
        # メタ分析
        meta_selection = self._analyze_results(results)
        
        return {
            "results": results,
            "meta_selection": meta_selection,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def _run_single(
        self,
        adapter_name: str,
        prompt: str,
        mode: str,
        timeout: Optional[int],
    ) -> Dict[str, Any]:
        """単一アダプタで推論実行"""
        adapter = get_adapter_by_name(adapter_name, timeout=timeout or 30)
        result = adapter.generate(prompt=prompt, mode=mode)
        
        return {
            "adapter": adapter_name,
            "output": result.get("text", ""),
            "latency_ms": result.get("latency_ms", 0),
            "drift": result.get("drift", 1.0),
            "status": "completed" if not result.get("error") else "error",
            "error": result.get("error"),
            "meta": result.get("meta", {}),
        }

    def _analyze_results(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        複数結果の分析・メタポリシー
        
        Returns:
            {
                "best_by_drift": adapter_name,
                "fastest": adapter_name,
                "consensus_confidence": 0.0-1.0,
                "recommendation": "adapter_name",
            }
        """
        if not results:
            return {}
        
        # 成功したものだけ
        successful = [r for r in results if r["status"] == "completed"]
        
        if not successful:
            return {"error": "All adapters failed"}
        
        # 最も drift が低い（安定している）
        best_by_drift = min(
            successful,
            key=lambda r: r.get("drift", 1.0)
        )
        
        # 最も速い
        fastest = min(
            successful,
            key=lambda r: r.get("latency_ms", float("inf"))
        )
        
        # 出力の合意度（簡易版）
        # 実装：各出力の最初の 100 文字が同じかどうか
        consensus_score = self._calculate_consensus(successful)
        
        return {
            "best_by_drift": best_by_drift["adapter"],
            "best_drift_value": best_by_drift.get("drift", 1.0),
            "fastest": fastest["adapter"],
            "fastest_latency_ms": fastest.get("latency_ms", 0),
            "consensus_confidence": consensus_score,
            "recommendation": (
                best_by_drift["adapter"]  # drift が最優先
                if best_by_drift.get("drift", 1.0) < 0.5
                else fastest["adapter"]  # fallback
            ),
            "model_count": len(successful),
        }

    def _calculate_consensus(self, results: List[Dict[str, Any]]) -> float:
        """複数モデルの出力合意度を計算（0-1）"""
        if len(results) < 2:
            return 1.0
        
        outputs = [r.get("output", "")[:100] for r in results]
        
        # 簡易実装：最初の100文字が同じの割合
        match_count = 0
        for i in range(len(outputs)):
            for j in range(i + 1, len(outputs)):
                if outputs[i] == outputs[j]:
                    match_count += 1
        
        total_pairs = len(results) * (len(results) - 1) // 2
        return match_count / total_pairs if total_pairs > 0 else 0.0


# ============================================================================
# 使用例
# ============================================================================
if __name__ == "__main__":
    runner = ParallelLLMRunner()
    
    result = runner.run_parallel(
        prompt="write hello world in python",
        mode="code",
    )
    
    # 結果表示
    print("\n=== 並列推論結果 ===\n")
    for r in result["results"]:
        print(f"Adapter: {r['adapter']}")
        print(f"  Latency: {r.get('latency_ms', 0):.1f}ms")
        print(f"  Drift: {r.get('drift', 0):.2f}")
        print(f"  Status: {r['status']}")
        print()
    
    print("\n=== メタ分析 ===\n")
    print(f"Best by Drift: {result['meta_selection'].get('best_by_drift')}")
    print(f"  (drift={result['meta_selection'].get('best_drift_value'):.2f})")
    print(f"Fastest: {result['meta_selection'].get('fastest')}")
    print(f"  (latency={result['meta_selection'].get('fastest_latency_ms'):.1f}ms)")
    print(f"Recommendation: {result['meta_selection'].get('recommendation')}")
    print(f"Consensus: {result['meta_selection'].get('consensus_confidence'):.2f}")
