"""
test_mini_learning_simulation.py
NoStall Commander のルーティングとスキル学習のシミュレーションテスト

実際のFastAPI/Hub/Miniプロセスを起動せずに、
commander.pyのロジックのみをシミュレーションしてテストする。
"""

import sys
import os
from unittest.mock import patch, MagicMock
from typing import Dict, Any
import logging

# commander.pyをモジュールとしてインポート
# 同じディレクトリからインポート
from pathlib import Path
import importlib.util

current_dir = Path(__file__).parent
commander_path = current_dir / "commander.py"

# commander.pyをモジュールとして動的に読み込む
spec = importlib.util.spec_from_file_location("commander", commander_path)
commander = importlib.util.module_from_spec(spec)
spec.loader.exec_module(commander)

# グローバル変数にアクセス
mini_scores = commander.mini_scores
mini_experience = commander.mini_experience
mini_skill_stats = commander.mini_skill_stats
isolated_minis = commander.isolated_minis

# 関数を取得
update_mini_score = commander.update_mini_score
detect_best_skill = commander.detect_best_skill
select_best_mini = commander.select_best_mini
classify_skill = commander.classify_skill
get_mini_health = commander.get_mini_health
DEFAULT_SKILL_MAP = commander.DEFAULT_SKILL_MAP

# ロガー設定
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("test_simulation")


def create_mock_mini_health_data() -> Dict[str, Any]:
    """
    仮想Mini2体の健康状態データを生成
    
    Returns
    -------
    Dict[str, Any]
        モックMini健康状態データ
    """
    return {
        "status": "ok",
        "minis": {
            "mini_001": {
                "host": "127.0.0.1",
                "task_port": 9001,
                "capabilities": ["heartbeat", "monitor", "task", "commit"],
                "health": "active",
                "load_score": 30.0,
                "skill": "general"  # 初期値
            },
            "mini_002": {
                "host": "127.0.0.1",
                "task_port": 9002,
                "capabilities": ["heartbeat", "monitor", "task", "commit"],
                "health": "active",
                "load_score": 25.0,
                "skill": "general"  # 初期値
            }
        }
    }


def simulate_task_execution(mini_id: str, operation: str, success: bool, verbose: bool = False):
    """
    タスク実行をシミュレーション
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    operation : str
        実行したoperation
    success : bool
        成功/失敗
    verbose : bool
        詳細ログを出力するか
    """
    if verbose:
        logger.info(f"  → Mini '{mini_id}' executed '{operation}': {'SUCCESS' if success else 'FAILED'}")
    update_mini_score(mini_id, success, operation=operation)
    
    if verbose:
        # skill統計を表示
        if mini_id in mini_skill_stats and operation in mini_skill_stats[mini_id]:
            stats = mini_skill_stats[mini_id][operation]
            success_rate = (stats["success"] / stats["total"] * 100) if stats["total"] > 0 else 0.0
            logger.info(f"    Skill stats: {operation} -> {stats['success']}/{stats['total']} ({success_rate:.1f}%)")
        
        # 推定skillを表示（3回以上データがある場合のみ）
        detected_skill = detect_best_skill(mini_id)
        if detected_skill != "general":
            logger.info(f"    Detected skill: {detected_skill}")


def print_mini_status():
    """各Miniの現在の状態を表示"""
    logger.info("=" * 80)
    logger.info("Mini Status Summary")
    logger.info("=" * 80)
    
    for mini_id in ["mini_001", "mini_002"]:
        logger.info(f"\nMini: {mini_id}")
        logger.info(f"  Health Score: {mini_scores.get(mini_id, 0)}")
        
        # 経験データ
        exp = mini_experience.get(mini_id, {})
        if exp:
            total = exp.get("total_count", 0)
            success = exp.get("success_count", 0)
            error = exp.get("error_count", 0)
            success_rate = (success / total * 100) if total > 0 else 0.0
            logger.info(f"  Experience: {success}/{total} success ({success_rate:.1f}%), {error} errors")
        
        # Skill統計
        if mini_id in mini_skill_stats:
            logger.info("  Skill Statistics:")
            for op, stats in mini_skill_stats[mini_id].items():
                total = stats.get("total", 0)
                success = stats.get("success", 0)
                if total > 0:
                    rate = (success / total * 100)
                    logger.info(f"    {op}: {success}/{total} ({rate:.1f}%)")
        
        # 推定skill
        detected_skill = detect_best_skill(mini_id)
        logger.info(f"  Detected Best Skill: {detected_skill}")
    
    logger.info("=" * 80)


def test_skill_learning_simulation():
    """スキル学習シミュレーションのメインテスト"""
    logger.info("=" * 80)
    logger.info("NoStall Commander - Skill Learning Simulation Test")
    logger.info("=" * 80)
    
    # グローバル変数をリセット
    mini_scores.clear()
    mini_experience.clear()
    mini_skill_stats.clear()
    isolated_minis.clear()
    
    # get_mini_health()をモック化
    mock_health_data = create_mock_mini_health_data()
    
    # get_mini_health()をモック関数で置き換え
    original_get_mini_health = commander.get_mini_health
    commander.get_mini_health = lambda: mock_health_data
    
    try:
        # Mini登録時にskill統計を初期化（get_mini_health()を呼び出す）
        health_data = get_mini_health()
        logger.info(f"Initialized {len(health_data.get('minis', {}))} Mini(s)")
        
        # ====== Phase 1: summarize × 10 ======
        logger.info("\n" + "=" * 80)
        logger.info("Phase 1: summarize × 10 (mini_001: 8成功/2失敗, mini_002: 6成功/4失敗)")
        logger.info("=" * 80)
        
        operation = "summarize"
        required_skill = classify_skill(operation)
        logger.info(f"Operation: {operation}, Required skill: {required_skill}")
        
        # mini_001: 8成功/2失敗
        logger.info("  Executing tasks for mini_001...")
        for i in range(8):
            simulate_task_execution("mini_001", operation, success=True, verbose=(i < 3))
        for i in range(2):
            simulate_task_execution("mini_001", operation, success=False, verbose=(i < 1))
        
        # mini_002: 6成功/4失敗
        logger.info("  Executing tasks for mini_002...")
        for i in range(6):
            simulate_task_execution("mini_002", operation, success=True, verbose=(i < 3))
        for i in range(4):
            simulate_task_execution("mini_002", operation, success=False, verbose=(i < 1))
        
        print_mini_status()
        
        # ====== Phase 2: markdown × 10 ======
        logger.info("\n" + "=" * 80)
        logger.info("Phase 2: markdown × 10 (mini_001: 3成功/7失敗, mini_002: 9成功/1失敗)")
        logger.info("=" * 80)
        
        operation = "markdown"
        required_skill = classify_skill(operation)
        logger.info(f"Operation: {operation}, Required skill: {required_skill}")
        
        # mini_001: 3成功/7失敗
        logger.info("  Executing tasks for mini_001...")
        for i in range(3):
            simulate_task_execution("mini_001", operation, success=True, verbose=(i < 2))
        for i in range(7):
            simulate_task_execution("mini_001", operation, success=False, verbose=(i < 2))
        
        # mini_002: 9成功/1失敗
        logger.info("  Executing tasks for mini_002...")
        for i in range(9):
            simulate_task_execution("mini_002", operation, success=True, verbose=(i < 3))
        for i in range(1):
            simulate_task_execution("mini_002", operation, success=False, verbose=True)
        
        print_mini_status()
        
        # ====== Phase 3: code_fix × 5 ======
        logger.info("\n" + "=" * 80)
        logger.info("Phase 3: code_fix × 5 (mini_001: 5成功/0失敗, mini_002: 2成功/3失敗)")
        logger.info("=" * 80)
        
        operation = "code_fix"
        required_skill = classify_skill(operation)
        logger.info(f"Operation: {operation}, Required skill: {required_skill}")
        
        # mini_001: 5成功/0失敗
        logger.info("  Executing tasks for mini_001...")
        for i in range(5):
            simulate_task_execution("mini_001", operation, success=True, verbose=(i < 3))
        
        # mini_002: 2成功/3失敗
        logger.info("  Executing tasks for mini_002...")
        for i in range(2):
            simulate_task_execution("mini_002", operation, success=True, verbose=(i < 2))
        for i in range(3):
            simulate_task_execution("mini_002", operation, success=False, verbose=(i < 2))
        
        print_mini_status()
        
        # ====== Phase 4: Mini選択テスト ======
        logger.info("\n" + "=" * 80)
        logger.info("Phase 4: Mini Selection Test (skill-based routing)")
        logger.info("=" * 80)
        
        test_cases = [
            ("summarize", "summarize"),
            ("markdown", "markdown"),
            ("code_fix", "code_fix"),
        ]
        
        for operation, expected_skill in test_cases:
            logger.info(f"\nTesting operation: {operation} (expected skill: {expected_skill})")
            
            required_skill = classify_skill(operation)
            selected = select_best_mini("commit", exclude_minis=None, required_skill=required_skill)
            
            if selected:
                mini_id, mini_info = selected
                detected_skill = detect_best_skill(mini_id)
                logger.info(f"  Selected: {mini_id}")
                logger.info(f"  Detected skill: {detected_skill}")
                logger.info(f"  Expected skill: {expected_skill}")
                
                # 期待されるskillと一致するか確認
                if detected_skill == expected_skill:
                    logger.info(f"  ✅ Skill match: {detected_skill} == {expected_skill}")
                else:
                    logger.warning(f"  ⚠️  Skill mismatch: {detected_skill} != {expected_skill}")
            else:
                logger.error(f"  ❌ No Mini selected for {operation}")
        
        # ====== 最終統計 ======
        logger.info("\n" + "=" * 80)
        logger.info("Final Statistics")
        logger.info("=" * 80)
        
        for mini_id in ["mini_001", "mini_002"]:
            logger.info(f"\nMini: {mini_id}")
            
            # 最終的なskill統計
            if mini_id in mini_skill_stats:
                logger.info("  Final Skill Statistics:")
                for op, stats in sorted(mini_skill_stats[mini_id].items()):
                    total = stats.get("total", 0)
                    success = stats.get("success", 0)
                    if total > 0:
                        rate = (success / total * 100)
                        logger.info(f"    {op}: {success}/{total} ({rate:.1f}%)")
            
            # 最終的な推定skill
            final_skill = detect_best_skill(mini_id)
            logger.info(f"  Final Detected Skill: {final_skill}")
        
        logger.info("\n" + "=" * 80)
        logger.info("Simulation Test Completed!")
        logger.info("=" * 80)
    
    finally:
        # モックを元に戻す
        commander.get_mini_health = original_get_mini_health


if __name__ == "__main__":
    test_skill_learning_simulation()

