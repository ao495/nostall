"""
generate_demo_tasks.py
デモタスク自動生成スクリプト

使い方:
    python -m no_stall.scripts.generate_demo_tasks

統合テスト用のデモタスクを自動生成します。
"""

import json
import random
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any


class DemoTaskGenerator:
    """デモタスク生成クラス"""
    
    def __init__(self, output_dir: Path = None):
        self.output_dir = output_dir or Path("demo_tasks")
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def generate_ambiguous_task(self) -> Dict[str, Any]:
        """曖昧なタスクを生成（ClarifyMini用）"""
        ambiguous_inputs = [
            "適当にやって",
            "いい感じに修正して",
            "もっと良くして",
            "そこそこでいいよ",
            "だいたいでOK",
            "なるべく早めに",
            "ほどほどに",
            "ざっくりで",
        ]
        
        return {
            "task_id": f"demo_ambiguous_{int(datetime.now().timestamp())}",
            "type": "ambiguous_clarify",
            "user_input": random.choice(ambiguous_inputs),
            "expected_flow": [
                "ClarifyMiniが明確化",
                "MessengerMiniがCommitMiniに伝達",
                "CommitMiniが作業",
                "MetaPromptMiniがログチェック",
                "RulesManagerMiniがELO更新"
            ],
            "created_at": datetime.now().isoformat()
        }
    
    def generate_chain_task(self) -> Dict[str, Any]:
        """タスクチェーン用のタスクを生成"""
        return {
            "task_id": f"demo_chain_{int(datetime.now().timestamp())}",
            "type": "task_chain",
            "chain": [
                {
                    "step": 0,
                    "task": "clarify",
                    "mini": "clarify_mini",
                    "input": "適当にコードを整理して"
                },
                {
                    "step": 1,
                    "task": "commit",
                    "mini": "commit_mini",
                    "input": "{step_0_output}"
                },
                {
                    "step": 2,
                    "task": "report",
                    "mini": "messenger_mini_001",
                    "input": "{step_1_output}"
                }
            ],
            "created_at": datetime.now().isoformat()
        }
    
    def generate_optimization_task(self) -> Dict[str, Any]:
        """最適化タスクを生成（MetaPromptMini用）"""
        return {
            "task_id": f"demo_optimize_{int(datetime.now().timestamp())}",
            "type": "optimization",
            "current_task": "clarify",
            "context": {
                "user_input": "適当にやって",
                "available_minis": ["clarify_mini", "commit_mini"],
                "history": []
            },
            "expected_output": {
                "recommended_mini": "clarify_mini",
                "reason": "曖昧な入力のため、明確化が必要"
            },
            "created_at": datetime.now().isoformat()
        }
    
    def generate_rules_update_task(self) -> Dict[str, Any]:
        """ルール更新タスクを生成（RulesManagerMini用）"""
        return {
            "task_id": f"demo_rules_{int(datetime.now().timestamp())}",
            "type": "rules_update",
            "operations": [
                {
                    "operation": "update_elo",
                    "mini_id": "test_mini_001",
                    "delta": 10.0
                },
                {
                    "operation": "update_synergy",
                    "mini_id_1": "test_mini_1",
                    "mini_id_2": "test_mini_2",
                    "synergy": 0.8
                },
                {
                    "operation": "update_threshold",
                    "threshold_name": "error_rate",
                    "value": 0.25
                }
            ],
            "created_at": datetime.now().isoformat()
        }
    
    def generate_integration_task(self) -> Dict[str, Any]:
        """統合タスクを生成（3Mini連携用）"""
        return {
            "task_id": f"demo_integration_{int(datetime.now().timestamp())}",
            "type": "integration",
            "description": "3Miniの連携をテストするタスク",
            "steps": [
                {
                    "step": 1,
                    "description": "MessengerMiniでタスクチェーン作成",
                    "mini": "messenger_mini_001",
                    "task": "create_task_chain",
                    "params": {
                        "chain_id": "demo_chain_001",
                        "tasks": [
                            {"task": "clarify", "mini": "clarify_mini"},
                            {"task": "commit", "mini": "commit_mini"}
                        ]
                    }
                },
                {
                    "step": 2,
                    "description": "MetaPromptMiniで最適化提案",
                    "mini": "metaprompt_mini_001",
                    "task": "optimize_next_step",
                    "params": {
                        "current_task": "clarify",
                        "context": {},
                        "available_minis": []
                    }
                },
                {
                    "step": 3,
                    "description": "RulesManagerMiniでELO更新",
                    "mini": "rules_manager_mini_001",
                    "task": "update_elo",
                    "params": {
                        "mini_id": "test_mini_001",
                        "delta": 5.0
                    }
                },
                {
                    "step": 4,
                    "description": "MessengerMiniでチェーン更新",
                    "mini": "messenger_mini_001",
                    "task": "update_task_chain",
                    "params": {
                        "chain_id": "demo_chain_001",
                        "step_result": {"status": "ok"},
                        "next_step": 1
                    }
                }
            ],
            "created_at": datetime.now().isoformat()
        }
    
    def generate_all(self, count: int = 5) -> List[Dict[str, Any]]:
        """全種類のデモタスクを生成"""
        tasks = []
        
        # 各タイプのタスクを生成
        for _ in range(count):
            tasks.append(self.generate_ambiguous_task())
            tasks.append(self.generate_chain_task())
            tasks.append(self.generate_optimization_task())
            tasks.append(self.generate_rules_update_task())
        
        # 統合タスクは1つだけ
        tasks.append(self.generate_integration_task())
        
        return tasks
    
    def save_tasks(self, tasks: List[Dict[str, Any]], filename: str = None):
        """タスクをファイルに保存"""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"demo_tasks_{timestamp}.json"
        
        output_file = self.output_dir / filename
        output_file.write_text(
            json.dumps(tasks, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
        
        print(f"✅ デモタスクを保存しました: {output_file}")
        print(f"   タスク数: {len(tasks)}")
        
        return output_file
    
    def generate_and_save(self, count: int = 5):
        """生成して保存"""
        print("🎲 デモタスクを生成中...")
        tasks = self.generate_all(count)
        output_file = self.save_tasks(tasks)
        
        print("\n📋 生成されたタスクタイプ:")
        task_types = {}
        for task in tasks:
            task_type = task.get("type", "unknown")
            task_types[task_type] = task_types.get(task_type, 0) + 1
        
        for task_type, count in task_types.items():
            print(f"   - {task_type}: {count}個")
        
        return output_file


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="デモタスク自動生成")
    parser.add_argument(
        "--count",
        type=int,
        default=5,
        help="各タイプのタスク生成数（デフォルト: 5）"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        help="出力ディレクトリ（デフォルト: demo_tasks）"
    )
    
    args = parser.parse_args()
    
    output_dir = Path(args.output_dir) if args.output_dir else None
    generator = DemoTaskGenerator(output_dir)
    generator.generate_and_save(args.count)


if __name__ == "__main__":
    main()







