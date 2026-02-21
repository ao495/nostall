"""
test_mini_learning_simulation.py
NoStall Commander のルーティングとスキル学習のシミュレーションテスト

実際の FastAPI / Hub / Mini プロセスを起動せずに、
commander.py のロジックのみをシミュレーションしてテストする。
"""

import sys
from pathlib import Path
from typing import Dict, Any
from unittest.mock import patch, MagicMock

# commander.py のパスを追加
commander_path = Path(__file__).parent / "no_stall"
sys.path.insert(0, str(commander_path))

# commander.py から必要な関数と変数をインポート
import commander
from commander import (
    update_mini_score,
    select_best_mini,
    detect_best_skill,
    mini_skill_stats,
    mini_experience,
    mini_scores,
    isolated_minis,
    DEFAULT_SKILL_MAP,
    logger
)

# ロガー設定（コンソール出力のみ）
import logging
logger.setLevel(logging.INFO)
logger.handlers.clear()
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
console_formatter = logging.Formatter(
    "[%(asctime)s] [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
console_handler.setFormatter(console_formatter)
logger.addHandler(console_handler)


# ====== モック用の仮想Miniデータ ======
MOCK_MINI_1 = {
    "mini-001": {
        "health": "active",
        "capabilities": ["clarify", "commit"],
        "host": "127.0.0.1",
        "task_port": 9001,
        "load_score": 30.0,
    }
}

MOCK_MINI_2 = {
    "mini-002": {
        "health": "active",
        "capabilities": ["clarify", "commit"],
        "host": "127.0.0.1",
        "task_port": 9002,
        "load_score": 25.0,
    }
}

MOCK_HEALTH_DATA = {
    "status": "ok",
    "minis": {
        **MOCK_MINI_1,
        **MOCK_MINI_2
    }
}


def mock_get_mini_health() -> Dict[str, Any]:
    """
    get_mini_health() のモック関数
    Mini2体の仮想データを返す
    """
    return MOCK_HEALTH_DATA


def print_separator(title: str = ""):
    """区切り線を出力"""
    print("\n" + "=" * 80)
    if title:
        print(f"  {title}")
        print("=" * 80)


def print_mini_stats():
    """Miniの統計情報を出力"""
    print("\n【Mini統計情報】")
    print("-" * 80)
    
    for mini_id in ["mini-001", "mini-002"]:
        print(f"\n[{mini_id}]")
        
        # スコア
        score = mini_scores.get(mini_id, 0)
        print(f"  スコア: {score}")
        
        # 経験データ
        exp = mini_experience.get(mini_id, {})
        success_count = exp.get("success_count", 0)
        error_count = exp.get("error_count", 0)
        total_count = exp.get("total_count", 0)
        success_rate = (success_count / total_count * 100) if total_count > 0 else 0.0
        print(f"  経験: 成功={success_count}, 失敗={error_count}, 合計={total_count}, 成功率={success_rate:.1f}%")
        
        # Skill統計
        stats = mini_skill_stats.get(mini_id, {})
        if stats:
            print(f"  Skill統計:")
            for operation, data in stats.items():
                op_success = data.get("success", 0)
                op_total = data.get("total", 0)
                op_rate = (op_success / op_total * 100) if op_total > 0 else 0.0
                print(f"    {operation}: {op_success}/{op_total} ({op_rate:.1f}%)")
        
        # 検出されたskill
        detected_skill = detect_best_skill(mini_id)
        print(f"  検出されたskill: {detected_skill}")


def simulate_task_execution(mini_id: str, operation: str, success: bool):
    """
    タスク実行をシミュレート
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    operation : str
        操作名（summarize, markdown, code_fix等）
    success : bool
        成功/失敗
    """
    update_mini_score(mini_id, success, operation=operation)
    
    status = "✓ 成功" if success else "✗ 失敗"
    print(f"  [{mini_id}] {operation}: {status}")


def test_mini_learning():
    """Mini学習のシミュレーションテスト"""
    
    print_separator("NoStall Commander スキル学習シミュレーションテスト")
    
    # 初期状態をクリア
    mini_scores.clear()
    mini_experience.clear()
    mini_skill_stats.clear()
    isolated_minis.clear()
    
    print("\n【初期状態】")
    print("Mini2体を準備: mini-001, mini-002")
    
    # get_mini_health() をモック化
    with patch.object(commander, 'get_mini_health', side_effect=mock_get_mini_health):
        
        # ====== Phase 1: summarize × 10 ======
        print_separator("Phase 1: summarize × 10 の実行")
        
        # mini-001: summarize を得意にする（8成功/10）
        # mini-002: summarize を苦手にする（3成功/10）
        print("\n[mini-001] summarize タスク × 10 (8成功/10)")
        for i in range(10):
            success = i not in [2, 7]  # 2回目と7回目を失敗
            simulate_task_execution("mini-001", "summarize", success)
        
        print("\n[mini-002] summarize タスク × 10 (3成功/10)")
        for i in range(10):
            success = i in [1, 5, 9]  # 1, 5, 9回目のみ成功
            simulate_task_execution("mini-002", "summarize", success)
        
        print_mini_stats()
        
        # ====== Phase 2: markdown × 10 ======
        print_separator("Phase 2: markdown × 10 の実行")
        
        # mini-001: markdown を苦手にする（2成功/10）
        # mini-002: markdown を得意にする（9成功/10）
        print("\n[mini-001] markdown タスク × 10 (2成功/10)")
        for i in range(10):
            success = i in [3, 6]  # 3, 6回目のみ成功
            simulate_task_execution("mini-001", "markdown", success)
        
        print("\n[mini-002] markdown タスク × 10 (9成功/10)")
        for i in range(10):
            success = i != 4  # 4回目のみ失敗
            simulate_task_execution("mini-002", "markdown", success)
        
        print_mini_stats()
        
        # ====== Phase 3: code_fix × 5 ======
        print_separator("Phase 3: code_fix × 5 の実行")
        
        # mini-001: code_fix を得意にする（5成功/5）
        # mini-002: code_fix を苦手にする（1成功/5）
        print("\n[mini-001] code_fix タスク × 5 (5成功/5)")
        for i in range(5):
            simulate_task_execution("mini-001", "code_fix", True)
        
        print("\n[mini-002] code_fix タスク × 5 (1成功/5)")
        for i in range(5):
            success = i == 2  # 2回目のみ成功
            simulate_task_execution("mini-002", "code_fix", success)
        
        print_mini_stats()
        
        # ====== Phase 4: select_best_mini() で選択確認 ======
        print_separator("Phase 4: select_best_mini() による選択確認")
        
        test_cases = [
            ("summarize", "summarize"),
            ("markdown", "markdown"),
            ("code_fix", "code_fix"),
        ]
        
        for operation, expected_skill in test_cases:
            print(f"\n【{operation} タスクの場合】")
            print(f"期待されるskill: {expected_skill}")
            
            result = select_best_mini(
                capability="commit",
                exclude_minis=None,
                required_skill=expected_skill
            )
            
            if result:
                selected_mini_id, selected_mini_info = result
                detected_skill = detect_best_skill(selected_mini_id)
                
                print(f"選択されたMini: {selected_mini_id}")
                print(f"検出されたskill: {detected_skill}")
                
                # 選択されたMiniのskill統計を表示
                stats = mini_skill_stats.get(selected_mini_id, {}).get(operation, {})
                op_success = stats.get("success", 0)
                op_total = stats.get("total", 0)
                op_rate = (op_success / op_total * 100) if op_total > 0 else 0.0
                print(f"{operation} の実績: {op_success}/{op_total} ({op_rate:.1f}%)")
                
                # 期待されるMiniを確認
                if operation == "summarize":
                    expected_mini = "mini-001"  # 8/10 vs 3/10
                elif operation == "markdown":
                    expected_mini = "mini-002"  # 2/10 vs 9/10
                elif operation == "code_fix":
                    expected_mini = "mini-001"  # 5/5 vs 1/5
                else:
                    expected_mini = None
                
                if expected_mini:
                    if selected_mini_id == expected_mini:
                        print(f"✓ 期待通り {expected_mini} が選択されました")
                    else:
                        print(f"⚠ 期待は {expected_mini} でしたが、{selected_mini_id} が選択されました")
            else:
                print("✗ Miniが選択されませんでした")
        
        # ====== 最終統計 ======
        print_separator("最終統計サマリー")
        print_mini_stats()
        
        print("\n【期待される結果】")
        print("- mini-001: summarize と code_fix が得意")
        print("- mini-002: markdown が得意")
        print("- select_best_mini() は各operationに応じて適切なMiniを選択する")


if __name__ == "__main__":
    test_mini_learning()

