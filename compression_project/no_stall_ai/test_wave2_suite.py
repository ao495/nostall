"""
test_wave2_suite.py
第2波検証バッテリー - Wave 2 Verification Suite (Third Evolution Compatible)

第三形態（GFlowNet + ZeroToken v2 + Mini Language）対応の検証バッテリー
"""
from __future__ import annotations

import requests
import json
import time
import argparse
from typing import Dict, Any, List
from pathlib import Path
from collections import defaultdict
from datetime import datetime
import sys

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

COMMANDER_URL = "http://127.0.0.1:8200"


class Wave2TestSuite:
    """
    第2波検証バッテリー（第三形態対応版）
    
    GFlowNet / ZeroToken v2 / Mini Language / HSA / Pattern Registry の動作を検証
    """
    
    def __init__(self):
        self.results = {
            "gflownet": [],
            "zero_token_v2": [],
            "mini_language": [],
            "hsa": [],
            "pattern_registry": [],
        }
    
    def run_all_tests(self) -> Dict[str, Any]:
        """
        すべてのテストを実行
        
        Returns
        -------
        Dict[str, Any]
            テスト結果のサマリー
        """
        print("=" * 60)
        print("第2波検証バッテリー開始（第三形態対応版）")
        print("=" * 60)
        
        # 1. GFlowNet テスト
        print("\n[1/5] GFlowNet Explorer テスト（探索最適化）")
        gflownet_results = self.test_gflownet()
        
        # 2. ZeroToken v2 テスト
        print("\n[2/5] ZeroToken v2 テスト（通信コスト削減）")
        zero_token_results = self.test_zero_token_v2()
        
        # 3. Mini Language テスト
        print("\n[3/5] Mini Language テスト（内部記号言語）")
        mini_language_results = self.test_mini_language()
        
        # 4. HSA テスト
        print("\n[4/5] HSA Memory テスト（長期記憶）")
        hsa_results = self.test_hsa()
        
        # 5. Pattern Registry テスト
        print("\n[5/5] Pattern Registry テスト（パターン学習）")
        pattern_results = self.test_pattern_registry()
        
        # サマリー
        summary = {
            "gflownet": gflownet_results,
            "zero_token_v2": zero_token_results,
            "mini_language": mini_language_results,
            "hsa": hsa_results,
            "pattern_registry": pattern_results,
        }
        
        self._print_summary(summary)
        
        return summary
    
    def test_gflownet(self) -> Dict[str, Any]:
        """
        GFlowNet Explorer テスト
        
        Returns
        -------
        Dict[str, Any]
            テスト結果
        """
        test_cases = [
            {
                "name": "複雑タスクでの探索分岐",
                "task_type": "create_mini",
                "target": "test_mini",
                "args": {
                    "language": "python",
                    "features": ["api", "database"],
                },
            },
            {
                "name": "環境構築タスクでの探索",
                "task_type": "setup_environment",
                "target": "dev_env",
                "args": {
                    "os": "windows",
                    "tools": ["python", "node"],
                },
            },
        ]
        
        results = []
        total_explorations = 0
        successful_explorations = 0
        total_branches = 0
        avg_branch_score = 0.0
        
        for test_case in test_cases:
            print(f"  テスト: {test_case['name']}")
            
            request = {
                "op": "clarify",
                "intent": test_case["task_type"],
                "args": {
                    "target": test_case["target"],
                    **test_case["args"],
                },
                "mode": "zero_token",
            }
            
            try:
                response = requests.post(
                    f"{COMMANDER_URL}/zero_token/loop",
                    json=request,
                    params={"max_iterations": 15},
                    timeout=120
                )
                response.raise_for_status()
                result = response.json()
                
                # Plan情報から探索統計を抽出
                plan = result.get("plan", {})
                exploration_stats = plan.get("exploration_stats", {})
                
                if exploration_stats:
                    total_explorations += 1
                    branches = exploration_stats.get("total_branches", 0)
                    total_branches += branches
                    best_score = exploration_stats.get("best_score", 0.0)
                    avg_branch_score += best_score
                    
                    if best_score > 0.7:  # 高スコアの探索を成功と見なす
                        successful_explorations += 1
                    
                    results.append({
                        "test_name": test_case["name"],
                        "total_branches": branches,
                        "best_score": best_score,
                        "pattern_usage_count": exploration_stats.get("pattern_usage_count", 0),
                        "self_correct_count": exploration_stats.get("self_correct_count", 0),
                        "zero_token_savings": exploration_stats.get("zero_token_savings", 0.0),
                    })
                    
                    print(f"    ブランチ数: {branches}, 最高スコア: {best_score:.3f}, ZeroToken削減: {exploration_stats.get('zero_token_savings', 0.0):.2%}")
                else:
                    print(f"    探索統計なし（通常ルーティング）")
                    results.append({
                        "test_name": test_case["name"],
                        "total_branches": 0,
                        "best_score": 0.0,
                    })
                
            except Exception as e:
                print(f"    エラー: {e}")
                results.append({
                    "test_name": test_case["name"],
                    "error": str(e),
                })
        
        avg_branch_score = avg_branch_score / total_explorations if total_explorations > 0 else 0.0
        exploration_success_rate = successful_explorations / total_explorations if total_explorations > 0 else 0.0
        
        return {
            "total_explorations": total_explorations,
            "successful_explorations": successful_explorations,
            "exploration_success_rate": exploration_success_rate,
            "total_branches": total_branches,
            "avg_branches_per_exploration": total_branches / total_explorations if total_explorations > 0 else 0.0,
            "avg_branch_score": avg_branch_score,
            "results": results,
        }
    
    def test_zero_token_v2(self) -> Dict[str, Any]:
        """
        ZeroToken v2 テスト
        
        Returns
        -------
        Dict[str, Any]
            テスト結果
        """
        test_cases = [
            {
                "name": "コード生成タスク",
                "task_type": "generate_code",
                "args": {
                    "language": "python",
                    "description": "Hello World",
                },
            },
            {
                "name": "設定ファイル生成タスク",
                "task_type": "generate_config",
                "args": {
                    "format": "json",
                    "settings": {"key": "value"},
                },
            },
        ]
        
        results = []
        total_loops = 0
        total_original_tokens = 0
        total_compressed_tokens = 0
        total_saved_tokens = 0
        
        for test_case in test_cases:
            print(f"  テスト: {test_case['name']}")
            
            request = {
                "op": "clarify",
                "intent": test_case["task_type"],
                "args": test_case["args"],
                "mode": "zero_token",
            }
            
            try:
                response = requests.post(
                    f"{COMMANDER_URL}/zero_token/loop",
                    json=request,
                    params={"max_iterations": 10},
                    timeout=60
                )
                response.raise_for_status()
                result = response.json()
                
                # ZeroToken統計を抽出
                metadata = result.get("metadata", {})
                zero_token_stats = metadata.get("zero_token_stats", {})
                
                if zero_token_stats:
                    total_loops += 1
                    original = zero_token_stats.get("original_tokens", 0)
                    compressed = zero_token_stats.get("compressed_tokens", 0)
                    saved = original - compressed
                    
                    total_original_tokens += original
                    total_compressed_tokens += compressed
                    total_saved_tokens += saved
                    
                    saving_ratio = zero_token_stats.get("saving_ratio", 0.0)
                    
                    results.append({
                        "test_name": test_case["name"],
                        "original_tokens": original,
                        "compressed_tokens": compressed,
                        "saved_tokens": saved,
                        "saving_ratio": saving_ratio,
                    })
                    
                    print(f"    削減率: {saving_ratio:.2%}, 削減トークン: {saved}")
                else:
                    print(f"    ZeroToken統計なし")
                    results.append({
                        "test_name": test_case["name"],
                        "saving_ratio": 0.0,
                    })
                
            except Exception as e:
                print(f"    エラー: {e}")
                results.append({
                    "test_name": test_case["name"],
                    "error": str(e),
                })
        
        avg_saving_ratio = (
            total_saved_tokens / total_original_tokens
            if total_original_tokens > 0 else 0.0
        )
        
        return {
            "total_loops": total_loops,
            "total_original_tokens": total_original_tokens,
            "total_compressed_tokens": total_compressed_tokens,
            "total_saved_tokens": total_saved_tokens,
            "avg_saving_ratio": avg_saving_ratio,
            "results": results,
        }
    
    def test_mini_language(self) -> Dict[str, Any]:
        """
        Mini Language テスト（簡易版：内部記号化の確認）
        
        Returns
        -------
        Dict[str, Any]
            テスト結果
        """
        # Mini Languageは内部実装なので、間接的に確認
        # ZeroToken v2の圧縮率が高い場合、Mini Languageが効いている可能性が高い
        
        return {
            "status": "indirect_test",
            "note": "Mini Language is tested indirectly via ZeroToken v2 compression",
        }
    
    def test_hsa(self) -> Dict[str, Any]:
        """
        HSA Memory テスト（簡易版：長期記憶の確認）
        
        Returns
        -------
        Dict[str, Any]
            テスト結果
        """
        # HSA Memoryは内部実装なので、間接的に確認
        # 複数回実行して、パターンが蓄積されるか確認
        
        return {
            "status": "indirect_test",
            "note": "HSA Memory is tested indirectly via pattern accumulation",
        }
    
    def test_pattern_registry(self) -> Dict[str, Any]:
        """
        Pattern Registry テスト
        
        Returns
        -------
        Dict[str, Any]
            テスト結果
        """
        # Pattern Registryの統計を取得
        try:
            response = requests.get(
                f"{COMMANDER_URL}/api/patterns/stats",
                timeout=10
            )
            if response.status_code == 200:
                stats = response.json()
                return {
                    "status": "ok",
                    "total_patterns": stats.get("total_patterns", 0),
                    "good_patterns": stats.get("good_patterns", 0),
                    "stats": stats,
                }
            else:
                return {
                    "status": "api_not_available",
                    "note": "Pattern Registry API not available",
                }
        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
            }
    
    def _print_summary(self, summary: Dict[str, Any]) -> None:
        """サマリーを表示"""
        print("\n" + "=" * 60)
        print("第2波検証バッテリー サマリー")
        print("=" * 60)
        
        # GFlowNet
        gflownet = summary.get("gflownet", {})
        if gflownet:
            print(f"\n[GFlowNet Explorer]")
            print(f"  探索回数: {gflownet.get('total_explorations', 0)}")
            print(f"  探索成功率: {gflownet.get('exploration_success_rate', 0.0)*100:.1f}%")
            print(f"  平均ブランチ数: {gflownet.get('avg_branches_per_exploration', 0.0):.1f}")
            print(f"  平均ブランチスコア: {gflownet.get('avg_branch_score', 0.0):.3f}")
        
        # ZeroToken v2
        zero_token = summary.get("zero_token_v2", {})
        if zero_token:
            print(f"\n[ZeroToken v2]")
            print(f"  平均削減率: {zero_token.get('avg_saving_ratio', 0.0)*100:.1f}%")
            print(f"  総削減トークン: {zero_token.get('total_saved_tokens', 0):,}")
        
        # Pattern Registry
        pattern = summary.get("pattern_registry", {})
        if pattern.get("status") == "ok":
            print(f"\n[Pattern Registry]")
            print(f"  総パターン数: {pattern.get('total_patterns', 0)}")
            print(f"  Good Pattern数: {pattern.get('good_patterns', 0)}")
        
        print("\n" + "=" * 60)


def main():
    """メイン処理"""
    parser = argparse.ArgumentParser(description="第2波検証バッテリー（第三形態対応版）")
    parser.add_argument(
        "--repeat",
        type=int,
        default=1,
        help="繰り返し回数（デフォルト: 1）",
    )
    parser.add_argument(
        "--snapshot",
        action="store_true",
        help="スナップショットを保存",
    )
    
    args = parser.parse_args()
    
    suite = Wave2TestSuite()
    
    all_results = []
    for i in range(args.repeat):
        print(f"\n{'=' * 60}")
        print(f"実行 {i + 1}/{args.repeat}")
        print(f"{'=' * 60}")
        
        results = suite.run_all_tests()
        all_results.append(results)
        
        if i < args.repeat - 1:
            print("\n5秒待機中...")
            time.sleep(5)
    
    # スナップショット保存
    if args.snapshot:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        snapshot_path = BASE / "logs" / "v2_wave2_snapshot" / f"snapshot_{timestamp}.json"
        snapshot_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(snapshot_path, "w", encoding="utf-8") as f:
            json.dump(all_results, f, indent=2, ensure_ascii=False)
        
        print(f"\nスナップショットを保存しました: {snapshot_path}")


if __name__ == "__main__":
    main()




