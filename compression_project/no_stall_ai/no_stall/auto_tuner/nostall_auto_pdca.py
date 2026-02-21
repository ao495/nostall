"""
NoStall Auto PDCA Tuner

reports/commander_cycles.jsonl のログを読み取り、
NoStall のパラメータを自動調整するモジュール。

Plan → Decide → Act の3ステップで動作。
"""
import sys
import os
import json
import argparse
from pathlib import Path
from typing import Dict, List, Any, Optional
from collections import defaultdict
from datetime import datetime

# プロジェクトルートをパスに追加
# auto_tuner/nostall_auto_pdca.py から compression_project まで
# no_stall_ai/no_stall/auto_tuner/ なので parents[4]
BASE = Path(__file__).resolve().parents[4]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))


class MetricsCollector:
    """Plan: ログからメトリクスを集計"""
    
    def __init__(self, log_file: Path):
        self.log_file = log_file
        self.global_metrics = {
            "total_cycles": 0,
            "success_count": 0,
            "total_latency_ms": 0.0,
            "clarify_used_count": 0,
        }
        self.mini_metrics: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
            "calls": 0,
            "success_count": 0,
            "error_count": 0,
            "total_latency_ms": 0.0,
        })
    
    def collect(self) -> Dict[str, Any]:
        """ログファイルを読み取り、メトリクスを集計"""
        if not self.log_file.exists():
            print(f"[WARNING] Log file not found: {self.log_file}")
            return self._get_results()
        
        try:
            with open(self.log_file, 'r', encoding='cp932', errors='ignore') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    
                    try:
                        cycle_data = json.loads(line)
                        self._process_cycle(cycle_data)
                    except json.JSONDecodeError as e:
                        print(f"[WARNING] Failed to parse line: {e}")
                        continue
        
        except Exception as e:
            print(f"[ERROR] Failed to read log file: {e}")
        
        return self._get_results()
    
    def _process_cycle(self, cycle_data: Dict[str, Any]):
        """1つのサイクルデータを処理"""
        self.global_metrics["total_cycles"] += 1
        
        # グローバルメトリクス
        if cycle_data.get("success", False):
            self.global_metrics["success_count"] += 1
        
        latency = cycle_data.get("total_elapsed_ms", 0.0)
        if latency:
            self.global_metrics["total_latency_ms"] += latency
        
        if cycle_data.get("clarify_used", False):
            self.global_metrics["clarify_used_count"] += 1
        
        # Mini ごとのメトリクス
        # ログフォーマットに応じて処理
        selected_clarify = cycle_data.get("selected_clarify_mini")
        selected_commit = cycle_data.get("selected_commit_mini")
        
        if selected_clarify:
            mini_id = selected_clarify
            self.mini_metrics[mini_id]["calls"] += 1
            if cycle_data.get("success", False):
                self.mini_metrics[mini_id]["success_count"] += 1
            else:
                self.mini_metrics[mini_id]["error_count"] += 1
        
        if selected_commit:
            mini_id = selected_commit
            self.mini_metrics[mini_id]["calls"] += 1
            if cycle_data.get("success", False):
                self.mini_metrics[mini_id]["success_count"] += 1
            else:
                self.mini_metrics[mini_id]["error_count"] += 1
        
        # minis 配列がある場合（新しいフォーマット）
        minis = cycle_data.get("minis", [])
        for mini_data in minis:
            mini_id = mini_data.get("mini_id")
            if not mini_id:
                continue
            
            self.mini_metrics[mini_id]["calls"] += 1
            
            if mini_data.get("success", False):
                self.mini_metrics[mini_id]["success_count"] += 1
            else:
                self.mini_metrics[mini_id]["error_count"] += 1
            
            mini_latency = mini_data.get("latency_ms", 0.0)
            if mini_latency:
                self.mini_metrics[mini_id]["total_latency_ms"] += mini_latency
    
    def _get_results(self) -> Dict[str, Any]:
        """集計結果を返す"""
        total = self.global_metrics["total_cycles"]
        
        # グローバルメトリクス計算
        success_rate = (self.global_metrics["success_count"] / total * 100) if total > 0 else 0.0
        avg_latency = (self.global_metrics["total_latency_ms"] / total) if total > 0 else 0.0
        clarify_usage_rate = (self.global_metrics["clarify_used_count"] / total * 100) if total > 0 else 0.0
        
        # Mini ごとのメトリクス計算
        mini_results = {}
        for mini_id, metrics in self.mini_metrics.items():
            calls = metrics["calls"]
            if calls == 0:
                continue
            
            success_count = metrics["success_count"]
            error_count = metrics["error_count"]
            
            mini_results[mini_id] = {
                "calls": calls,
                "success_rate": (success_count / calls * 100) if calls > 0 else 0.0,
                "error_rate": (error_count / calls * 100) if calls > 0 else 0.0,
                "avg_latency_ms": (metrics["total_latency_ms"] / calls) if calls > 0 else 0.0,
            }
        
        return {
            "global": {
                "total_cycles": total,
                "success_rate": success_rate,
                "avg_latency_ms": avg_latency,
                "clarify_usage_rate": clarify_usage_rate,
            },
            "minis": mini_results,
        }


class TunerDecision:
    """Decide: チューニング方針を決定"""
    
    def __init__(self, metrics: Dict[str, Any], current_config: Dict[str, Any]):
        self.metrics = metrics
        self.current_config = current_config
        self.changes: Dict[str, Any] = {}
    
    def decide(self) -> Dict[str, Any]:
        """チューニング方針を決定"""
        # グローバルメトリクス取得
        global_metrics = self.metrics.get("global", {})
        mini_metrics = self.metrics.get("minis", {})
        
        # 現在の設定取得
        default_profile = self.current_config.get("profiles", {}).get("default", {})
        mini_overrides = self.current_config.get("mini_overrides", {})
        
        # 新しい設定を構築
        new_config = {
            "profiles": {
                "default": {}
            },
            "mini_overrides": {}
        }
        
        # 1. clarify_threshold の調整
        current_threshold = default_profile.get("clarify_threshold", 0.40)
        clarify_usage = global_metrics.get("clarify_usage_rate", 0.0)
        
        new_threshold = current_threshold
        if clarify_usage >= 40.0:
            new_threshold = min(1.0, current_threshold + 0.05)
            self.changes["clarify_threshold"] = {
                "before": current_threshold,
                "after": new_threshold,
                "reason": f"clarify_usage_rate ({clarify_usage:.1f}%) >= 40%"
            }
        elif clarify_usage < 15.0:
            new_threshold = max(0.0, current_threshold - 0.05)
            self.changes["clarify_threshold"] = {
                "before": current_threshold,
                "after": new_threshold,
                "reason": f"clarify_usage_rate ({clarify_usage:.1f}%) < 15%"
            }
        
        new_config["profiles"]["default"]["clarify_threshold"] = new_threshold
        
        # 2. retry 回数の調整
        success_rate = global_metrics.get("success_rate", 0.0)
        
        current_retry_commit = default_profile.get("max_retries_commit", 2)
        current_retry_clarify = default_profile.get("max_retries_clarify", 3)
        
        new_retry_commit = current_retry_commit
        new_retry_clarify = current_retry_clarify
        
        if success_rate < 70.0:
            new_retry_commit = min(4, current_retry_commit + 1)
            new_retry_clarify = min(4, current_retry_clarify + 1)
            self.changes["max_retries_commit"] = {
                "before": current_retry_commit,
                "after": new_retry_commit,
                "reason": f"success_rate ({success_rate:.1f}%) < 70%"
            }
            self.changes["max_retries_clarify"] = {
                "before": current_retry_clarify,
                "after": new_retry_clarify,
                "reason": f"success_rate ({success_rate:.1f}%) < 70%"
            }
        elif success_rate > 95.0:
            new_retry_commit = max(1, current_retry_commit - 1)
            new_retry_clarify = max(1, current_retry_clarify - 1)
            self.changes["max_retries_commit"] = {
                "before": current_retry_commit,
                "after": new_retry_commit,
                "reason": f"success_rate ({success_rate:.1f}%) > 95%"
            }
            self.changes["max_retries_clarify"] = {
                "before": current_retry_clarify,
                "after": new_retry_clarify,
                "reason": f"success_rate ({success_rate:.1f}%) > 95%"
            }
        
        new_config["profiles"]["default"]["max_retries_commit"] = new_retry_commit
        new_config["profiles"]["default"]["max_retries_clarify"] = new_retry_clarify
        
        # 3. Mini weight の調整
        for mini_id, metrics in mini_metrics.items():
            success_rate = metrics.get("success_rate", 0.0)
            error_rate = metrics.get("error_rate", 0.0)
            calls = metrics.get("calls", 0)
            
            if calls == 0:
                continue
            
            # 現在の weight を取得（デフォルトは 1.0）
            current_weight = mini_overrides.get(mini_id, {}).get("weight", 1.0)
            new_weight = current_weight
            
            # 失敗連発チェック
            if error_rate > 20.0:
                new_weight = max(0.0, current_weight - 0.10)
                self.changes[f"mini_{mini_id}_weight"] = {
                    "before": current_weight,
                    "after": new_weight,
                    "reason": f"error_rate ({error_rate:.1f}%) > 20%"
                }
            # success率による調整
            elif success_rate > 90.0:
                new_weight = min(2.0, current_weight + 0.05)
                if new_weight != current_weight:
                    self.changes[f"mini_{mini_id}_weight"] = {
                        "before": current_weight,
                        "after": new_weight,
                        "reason": f"success_rate ({success_rate:.1f}%) > 90%"
                    }
            elif success_rate < 60.0:
                new_weight = max(0.0, current_weight - 0.05)
                if new_weight != current_weight:
                    self.changes[f"mini_{mini_id}_weight"] = {
                        "before": current_weight,
                        "after": new_weight,
                        "reason": f"success_rate ({success_rate:.1f}%) < 60%"
                    }
            
            # Mini override を設定
            if mini_id not in new_config["mini_overrides"]:
                new_config["mini_overrides"][mini_id] = {}
            
            new_config["mini_overrides"][mini_id]["weight"] = new_weight
        
        # 既存の override を保持（変更がない場合）
        for mini_id, override in mini_overrides.items():
            if mini_id not in new_config["mini_overrides"]:
                new_config["mini_overrides"][mini_id] = override
        
        return new_config


class ConfigManager:
    """Act: config ファイルの読み書き"""
    
    def __init__(self, config_file: Path):
        self.config_file = config_file
    
    def load(self) -> Dict[str, Any]:
        """設定ファイルを読み込む"""
        if not self.config_file.exists():
            return self._get_default_config()
        
        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"[WARNING] Failed to load config: {e}, using default")
            return self._get_default_config()
    
    def save(self, config: Dict[str, Any]):
        """設定ファイルを保存"""
        try:
            # ディレクトリが存在しない場合は作成
            self.config_file.parent.mkdir(parents=True, exist_ok=True)
            
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            
            print(f"[SUCCESS] Config saved to: {self.config_file}")
        except Exception as e:
            print(f"[ERROR] Failed to save config: {e}")
            raise
    
    def _get_default_config(self) -> Dict[str, Any]:
        """デフォルト設定を返す"""
        return {
            "profiles": {
                "default": {
                    "clarify_threshold": 0.40,
                    "max_retries_commit": 2,
                    "max_retries_clarify": 3
                }
            },
            "mini_overrides": {}
        }


def print_changes(changes: Dict[str, Any]):
    """変更点を見やすい形式で表示"""
    if not changes:
        print("\n[INFO] No changes detected.")
        return
    
    print("\n" + "=" * 60)
    print("CHANGES DETECTED")
    print("=" * 60)
    
    for key, change in changes.items():
        before = change.get("before", "N/A")
        after = change.get("after", "N/A")
        reason = change.get("reason", "")
        
        print(f"\n{key}:")
        print(f"  Before: {before}")
        print(f"  After:  {after}")
        if reason:
            print(f"  Reason: {reason}")


def print_metrics(metrics: Dict[str, Any]):
    """メトリクスを見やすい形式で表示"""
    print("\n" + "=" * 60)
    print("METRICS SUMMARY")
    print("=" * 60)
    
    global_metrics = metrics.get("global", {})
    print(f"\nGlobal Metrics:")
    print(f"  Total Cycles:      {global_metrics.get('total_cycles', 0)}")
    print(f"  Success Rate:      {global_metrics.get('success_rate', 0.0):.1f}%")
    print(f"  Avg Latency:       {global_metrics.get('avg_latency_ms', 0.0):.2f} ms")
    print(f"  Clarify Usage:     {global_metrics.get('clarify_usage_rate', 0.0):.1f}%")
    
    mini_metrics = metrics.get("minis", {})
    if mini_metrics:
        print(f"\nMini Metrics:")
        for mini_id, metrics_data in mini_metrics.items():
            print(f"  {mini_id}:")
            print(f"    Calls:          {metrics_data.get('calls', 0)}")
            print(f"    Success Rate:   {metrics_data.get('success_rate', 0.0):.1f}%")
            print(f"    Error Rate:     {metrics_data.get('error_rate', 0.0):.1f}%")
            print(f"    Avg Latency:    {metrics_data.get('avg_latency_ms', 0.0):.2f} ms")


def main():
    """メイン処理"""
    parser = argparse.ArgumentParser(description="NoStall Auto PDCA Tuner")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="変更点を表示するが、設定ファイルは更新しない"
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="設定ファイルを更新する"
    )
    parser.add_argument(
        "--log-file",
        type=str,
        default=None,
        help="ログファイルのパス（デフォルト: reports/commander_cycles.jsonl）"
    )
    parser.add_argument(
        "--config-file",
        type=str,
        default=None,
        help="設定ファイルのパス（デフォルト: config/routing_profiles.json）"
    )
    
    args = parser.parse_args()
    
    if not args.dry_run and not args.apply:
        parser.print_help()
        print("\n[ERROR] --dry-run or --apply must be specified")
        sys.exit(1)
    
    # パス設定
    # ファイルパスからプロジェクトルートを取得
    # no_stall_ai/no_stall/auto_tuner/nostall_auto_pdca.py なので parents[3] で compression_project
    script_path = Path(__file__).resolve()
    project_root = script_path.parents[3]  # compression_project
    
    if args.log_file:
        log_file = Path(args.log_file)
    else:
        log_file = project_root / "no_stall_ai" / "no_stall" / "reports" / "commander_cycles.jsonl"
    
    if args.config_file:
        config_file = Path(args.config_file)
    else:
        config_file = project_root / "config" / "routing_profiles.json"
    
    print(f"[INFO] Log file: {log_file}")
    print(f"[INFO] Config file: {config_file}")
    
    # Plan: メトリクス集計
    print("\n[PLAN] Collecting metrics...")
    collector = MetricsCollector(log_file)
    metrics = collector.collect()
    print_metrics(metrics)
    
    # Decide: チューニング方針決定
    print("\n[DECIDE] Determining tuning strategy...")
    config_manager = ConfigManager(config_file)
    current_config = config_manager.load()
    
    tuner = TunerDecision(metrics, current_config)
    new_config = tuner.decide()
    
    # Act: 変更点表示 or 適用
    print_changes(tuner.changes)
    
    if args.dry_run:
        print("\n[DRY RUN] No changes applied.")
    elif args.apply:
        print("\n[ACT] Applying changes...")
        config_manager.save(new_config)
        print("[SUCCESS] Configuration updated successfully!")


if __name__ == "__main__":
    main()

