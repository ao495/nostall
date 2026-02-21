"""
collect_pdca_logs.py
PDCAログを効率的に蓄積するための自動テストスクリプト

複数のリクエストを自動送信して、Execution/Evaluation/Improvementログを生成
"""
import requests
import time
import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any
import random

COMMANDER_URL = "http://127.0.0.1:8200/multi/zero_token/route"

# テスト用のリクエストパターン（多様性注入モード）
# NoStallが「同じ経験はもう要らない」と判断しないよう、意図的に多様なパターンを生成
def generate_diverse_request(base_op: str, base_intent: str, index: int) -> Dict[str, Any]:
    """多様なパターンのリクエストを生成"""
    # intentにバリエーションを追加
    intent_variants = [
        f"{base_intent}",
        f"{base_intent}_alt",
        f"{base_intent}_variant",
        f"{base_intent}_constrained",
        f"{base_intent}_priority_high",
        f"{base_intent}_priority_low",
        f"{base_intent}_with_context",
        f"{base_intent}_detailed",
    ]
    intent = intent_variants[index % len(intent_variants)]
    
    # argsに意味のある差分を入れる
    if base_op == "clarify":
        text_variants = [
            "Please clarify this simple statement.",
            "Can you explain this clearly?",
            "I need clarification on this point.",
            "Please provide more details about this.",
            "Help me understand this better.",
            "Could you explain this in simple terms?",
            "I need more information about this topic.",
            "Please confirm what this means.",
            "What does this mean?",
            "Can you break this down for me?",
            # 制約ありのパターン
            "Please clarify this statement with specific examples.",
            "I need a detailed explanation with step-by-step guidance.",
            "Can you clarify this considering the following constraints?",
            # 優先度を明示したパターン
            "URGENT: Please clarify this immediately.",
            "LOW PRIORITY: When you have time, please explain this.",
            # コンテキスト付きパターン
            "Given the context of previous discussions, please clarify this.",
            "In the context of the current project, what does this mean?",
        ]
        args = {
            "text": text_variants[index % len(text_variants)],
        }
        # priorityとconstraintsを条件付きで追加
        if index % 3 == 0:
            args["priority"] = ["high", "low", "medium"][index % 3]
        if index % 5 == 0:
            args["constraints"] = {"max_length": 200}
    elif base_op == "check":
        text_variants = [
            "Please check the current status.",
            "Verify the current state.",
            "Check if everything is working correctly.",
            "Please verify the current configuration.",
            "Check the system health.",
            # 制約ありのパターン
            "Check the current status with detailed diagnostics.",
            "Verify the state considering recent changes.",
            # 優先度を明示したパターン
            "URGENT: Check the critical systems immediately.",
            "LOW PRIORITY: When convenient, verify the state.",
        ]
        args = {
            "text": text_variants[index % len(text_variants)],
            "detailed": True if index % 3 == 0 else False,
            "include_history": True if index % 4 == 0 else False,
        }
    else:
        args = {"text": f"Please {base_op} this."}
    
    return {
        "op": base_op,
        "intent": intent,
        "args": args,
    }

# ベースパターン（多様性生成の種）
BASE_PATTERNS = [
    {"op": "clarify", "intent": "test_pdca_clarify"},
    {"op": "clarify", "intent": "test_pdca_query"},
    {"op": "clarify", "intent": "test_pdca_help"},
    {"op": "clarify", "intent": "test_pdca_task"},
    {"op": "check", "intent": "test_pdca_check"},
    {"op": "check", "intent": "test_pdca_status"},
]

def send_request(request_data: Dict[str, Any], timeout: float = 15.0) -> Dict[str, Any]:
    """リクエストを送信してレスポンスを取得"""
    try:
        response = requests.post(
            COMMANDER_URL,
            json=request_data,
            timeout=timeout
        )
        if response.status_code == 200:
            return {
                "status": "ok",
                "data": response.json(),
                "error": None
            }
        else:
            return {
                "status": "error",
                "data": None,
                "error": f"HTTP {response.status_code}: {response.text[:200]}"
            }
    except requests.exceptions.Timeout:
        return {
            "status": "timeout",
            "data": None,
            "error": "Request timeout"
        }
    except Exception as e:
        return {
            "status": "error",
            "data": None,
            "error": str(e)
        }

def get_pattern_registry_stats() -> Dict[str, Any]:
    """Pattern Registryの統計を取得"""
    stats = {
        "good_pattern_count": 0,
        "bad_pattern_count": 0,
        "total_pattern_count": 0,
    }
    
    registry_path = Path("pattern_registry.json")
    if registry_path.exists():
        try:
            registry = json.loads(registry_path.read_text(encoding="utf-8"))
            for pattern in registry.values():
                if isinstance(pattern, dict):
                    stats["total_pattern_count"] += 1
                    if pattern.get("is_good_pattern", False):
                        stats["good_pattern_count"] += 1
                    elif pattern.get("is_bad_pattern", False):
                        stats["bad_pattern_count"] += 1
        except:
            pass
    
    return stats

def get_log_stats() -> Dict[str, Any]:
    """現在のログ統計を取得"""
    stats = {
        "execution_count": 0,
        "evaluation_count": 0,
        "improvement_count": 0,
        "latest_execution": None,
        "latest_evaluation": None,
        "latest_improvement": None,
    }
    
    execution_log = Path("logs/pdca/execution.jsonl")
    evaluation_log = Path("logs/pdca/evaluation.jsonl")
    improvement_log = Path("logs/pdca/improvement.jsonl")
    
    # Execution統計
    if execution_log.exists():
        lines = execution_log.read_text(encoding="utf-8").strip().split("\n")
        stats["execution_count"] = len([l for l in lines if l.strip()])
        if stats["execution_count"] > 0:
            try:
                stats["latest_execution"] = json.loads(lines[-1])
            except:
                pass
    
    # Evaluation統計
    if evaluation_log.exists():
        lines = evaluation_log.read_text(encoding="utf-8").strip().split("\n")
        stats["evaluation_count"] = len([l for l in lines if l.strip()])
        if stats["evaluation_count"] > 0:
            try:
                stats["latest_evaluation"] = json.loads(lines[-1])
            except:
                pass
    
    # Improvement統計
    if improvement_log.exists():
        lines = improvement_log.read_text(encoding="utf-8").strip().split("\n")
        stats["improvement_count"] = len([l for l in lines if l.strip()])
        if stats["improvement_count"] > 0:
            try:
                stats["latest_improvement"] = json.loads(lines[-1])
            except:
                pass
    
    return stats

def print_stats(stats: Dict[str, Any], pattern_stats: Dict[str, Any] = None):
    """統計を表示"""
    print(f"\n{'='*60}")
    print(f"[統計] PDCAログ統計")
    print(f"{'='*60}")
    print(f"Executionログ: {stats['execution_count']}件")
    print(f"Evaluationログ: {stats['evaluation_count']}件")
    print(f"Improvementログ: {stats['improvement_count']}件")
    
    if pattern_stats:
        print(f"\n[Pattern Registry]")
        print(f"  GoodPattern: {pattern_stats['good_pattern_count']}件")
        print(f"  BADPattern: {pattern_stats['bad_pattern_count']}件")
        print(f"  合計: {pattern_stats['total_pattern_count']}件")
    
    if stats["latest_execution"]:
        latest = stats["latest_execution"]
        print(f"\n最新Execution:")
        print(f"  task_id: {latest.get('task_id', '')[:16]}...")
        print(f"  commander_id: {latest.get('commander_id', 'N/A')}")
        print(f"  op: {latest.get('op', 'N/A')}")
    
    if stats["latest_evaluation"]:
        latest = stats["latest_evaluation"]
        print(f"\n最新Evaluation:")
        print(f"  score: {latest.get('score', 0.0):.3f}")
        print(f"  anomaly: {latest.get('anomaly', False)}")
        print(f"  response_quality: {latest.get('response_quality', 'N/A')}")
    
    if stats["latest_improvement"]:
        latest = stats["latest_improvement"]
        print(f"\n最新Improvement:")
        print(f"  commander_id: {latest.get('commander_id', 'N/A')}")
        print(f"  actions: {len(latest.get('actions', []))}件")
        if latest.get('actions'):
            for action in latest['actions']:
                print(f"    - {action.get('type', 'unknown')}: {action.get('adjustment', action.get('penalty', 'N/A'))}")
    
    print(f"{'='*60}\n")

def main():
    """メイン処理"""
    print("="*60)
    print("[PDCA] PDCAログ自動蓄積スクリプト")
    print("="*60)
    
    # 開始時にheartbeatを初期化
    heartbeat_path = Path("logs/_heartbeat.txt")
    heartbeat_path.parent.mkdir(parents=True, exist_ok=True)
    heartbeat_path.write_text(f"started: {time.time()}\n", encoding="utf-8")
    
    # 初期統計
    initial_stats = get_log_stats()
    initial_pattern_stats = get_pattern_registry_stats()
    print("\n[初期状態]")
    print_stats(initial_stats, initial_pattern_stats)
    
    # リクエスト回数の設定（目標件数まで到達するために必要な分だけ）
    current_count = initial_stats["execution_count"]
    target_count = 500  # フェーズA: 成長の助走から分散開始まで（373 → 500件）
    num_requests = max(1, target_count - current_count)
    
    print(f"\n[現在] Executionログ: {current_count}件")
    print(f"[目標] {target_count}件まで到達")
    print(f"[送信] 追加で{num_requests}件のリクエストを送信します...")
    print(f"リクエスト間隔: 2秒（PDCA処理の完了を待つため）")
    print(f"[注意] パターン抽出は10件ごとに自動実行されます\n")
    
    success_count = 0
    error_count = 0
    
    # リクエスト統計（Clarify/Check比率を追跡）
    request_stats = {"clarify": 0, "check": 0, "other": 0}
    
    for i in range(num_requests):
        # Clarify比率を上げるため、70%の確率でClarifyを選択
        if random.random() < 0.7:
            # Clarify操作を選択
            base_patterns = [p for p in BASE_PATTERNS if p["op"] == "clarify"]
        else:
            # Check操作を選択
            base_patterns = [p for p in BASE_PATTERNS if p["op"] == "check"]
        
        # ベースパターンを選択
        base_pattern = random.choice(base_patterns) if base_patterns else BASE_PATTERNS[0]
        
        # 多様なパターンのリクエストを生成（インデックスにランダム性を追加）
        variation_index = i + random.randint(0, 1000)  # ランダム性を追加
        request_data = generate_diverse_request(
            base_pattern["op"],
            base_pattern["intent"],
            variation_index
        )
        request_stats[request_data["op"]] = request_stats.get(request_data["op"], 0) + 1
        
        print(f"[{i+1}/{num_requests}] {request_data['op']} リクエスト送信中...", end=" ", flush=True)
        
        result = send_request(request_data)
        
        if result["status"] == "ok":
            print("[OK]")
            success_count += 1
        elif result["status"] == "timeout":
            print("[TIMEOUT]")
            error_count += 1
        else:
            print(f"[ERROR] {result['error']}")
            error_count += 1
        
        # リクエスト間隔（最後のリクエスト後は待機不要）
        if i < num_requests - 1:
            time.sleep(2)
        
        # 10件ごとに進捗とパターン統計を詳細表示
        if (i + 1) % 10 == 0:
            current_stats = get_log_stats()
            current_pattern_stats = get_pattern_registry_stats()
            
            # GoodPatternの成長を計算
            good_growth = current_pattern_stats['good_pattern_count'] - initial_pattern_stats['good_pattern_count']
            
            print(f"\n{'='*60}")
            print(f"[進捗] {i+1}/{num_requests}件完了 ({((i+1)/num_requests*100):.1f}%)")
            print(f"{'='*60}")
            print(f"Executionログ: {current_stats['execution_count']}件 (+{current_stats['execution_count'] - initial_stats['execution_count']}件)")
            print(f"Evaluationログ: {current_stats['evaluation_count']}件 (+{current_stats['evaluation_count'] - initial_stats['evaluation_count']}件)")
            print(f"Improvementログ: {current_stats['improvement_count']}件 (+{current_stats['improvement_count'] - initial_stats['improvement_count']}件)")
            print(f"\n[Pattern Registry]")
            print(f"  GoodPattern: {current_pattern_stats['good_pattern_count']}件 ({'+' if good_growth > 0 else ''}{good_growth}件)")
            print(f"  BADPattern: {current_pattern_stats['bad_pattern_count']}件")
            print(f"  合計: {current_pattern_stats['total_pattern_count']}件")
            
            # 最新のEvaluation結果を表示
            if current_stats['latest_evaluation']:
                latest_eval = current_stats['latest_evaluation']
                print(f"\n[最新Evaluation]")
                print(f"  score: {latest_eval.get('score', 0.0):.3f}")
                print(f"  response_quality: {latest_eval.get('response_quality', 'N/A')}")
                print(f"  residual_quality: {latest_eval.get('residual_quality', 'N/A')}")
            
            print(f"{'='*60}\n")
    
    # 最終統計
    print("\n" + "="*60)
    print("[完了] 蓄積完了")
    print("="*60)
    print(f"成功: {success_count}件")
    print(f"エラー: {error_count}件")
    
    final_stats = get_log_stats()
    final_pattern_stats = get_pattern_registry_stats()
    print("\n[最終状態]")
    print_stats(final_stats, final_pattern_stats)
    
    # 増加分を計算
    execution_added = final_stats["execution_count"] - initial_stats["execution_count"]
    evaluation_added = final_stats["evaluation_count"] - initial_stats["evaluation_count"]
    improvement_added = final_stats["improvement_count"] - initial_stats["improvement_count"]
    
    print(f"\n[追加] 今回追加されたログ:")
    print(f"  Execution: +{execution_added}件")
    print(f"  Evaluation: +{evaluation_added}件")
    print(f"  Improvement: +{improvement_added}件")
    
    # リクエスト統計を表示
    total_requests = sum(request_stats.values())
    if total_requests > 0:
        clarify_ratio = (request_stats.get("clarify", 0) / total_requests) * 100
        check_ratio = (request_stats.get("check", 0) / total_requests) * 100
        print(f"\n[リクエスト統計]")
        print(f"  Clarify: {request_stats.get('clarify', 0)}件 ({clarify_ratio:.1f}%)")
        print(f"  Check: {request_stats.get('check', 0)}件 ({check_ratio:.1f}%)")
        print(f"  その他: {request_stats.get('other', 0)}件")
    
    # Pattern Registryの成長を詳細表示
    pattern_growth = final_pattern_stats["good_pattern_count"] - initial_pattern_stats["good_pattern_count"]
    bad_pattern_growth = final_pattern_stats["bad_pattern_count"] - initial_pattern_stats["bad_pattern_count"]
    
    print(f"\n[Pattern Registry 成長]")
    print(f"  GoodPattern: {initial_pattern_stats['good_pattern_count']}件 → {final_pattern_stats['good_pattern_count']}件 ({'+' if pattern_growth > 0 else ''}{pattern_growth}件)")
    print(f"  BADPattern: {initial_pattern_stats['bad_pattern_count']}件 → {final_pattern_stats['bad_pattern_count']}件 ({'+' if bad_pattern_growth > 0 else ''}{bad_pattern_growth}件)")
    print(f"  合計: {initial_pattern_stats['total_pattern_count']}件 → {final_pattern_stats['total_pattern_count']}件")
    
    if pattern_growth > 0:
        print(f"\n[SUCCESS] GoodPatternが {pattern_growth}件 増加しました！")
        print(f"  → NoStallの「勝ちパターン」が増えています")
    elif pattern_growth == 0 and execution_added > 0:
        print(f"\n[INFO] GoodPattern数は変化なし（{final_pattern_stats['good_pattern_count']}件）")
        print(f"  → パターン抽出は10件ごとに実行されます")
        print(f"  → ログがさらに増えるとGoodPatternも増える可能性があります")
    
    print(f"\n{'='*60}")
    print(f"[完了] ログ蓄積完了！")
    print(f"{'='*60}")
    print(f"次はダッシュボードで成長を観察しましょう: http://localhost:8501")
    print(f"  - Commander ELO推移")
    print(f"  - Pattern Registry可視化")
    print(f"  - GoodPattern一覧")
    
    # 完了フラグを書き込む（自動判定用）
    done_flag_path = Path("logs/_last_run_done.flag")
    done_flag_path.parent.mkdir(parents=True, exist_ok=True)
    done_flag_path.write_text(f"done\ncompleted_at: {time.time()}\nexecution_count: {final_stats['execution_count']}\n", encoding="utf-8")
    print(f"[Flag] 完了フラグを書き込みました: {done_flag_path}")
    
    # Heartbeatをクリア（処理完了したので不要）
    heartbeat_path = Path("logs/_heartbeat.txt")
    if heartbeat_path.exists():
        heartbeat_path.unlink()

if __name__ == "__main__":
    main()

