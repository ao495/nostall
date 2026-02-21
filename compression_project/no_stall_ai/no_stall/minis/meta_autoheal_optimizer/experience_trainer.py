"""
experience_trainer.py
Experience-Based Self-Training（経験学習モード）

Auto-Heal失敗事例を教材として扱い、改善ルールを生成する
"""
import json
import logging
import requests
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from collections import Counter

logger = logging.getLogger("meta_autoheal_optimizer")

# パス設定
BASE_DIR = Path(__file__).resolve().parents[4]  # compression_projectまで
ERROR_HISTORY_PATH = (
    BASE_DIR / "no_stall_ai" / "no_stall" / "minis" / "error_detect_mini" / "error_history.jsonl"
)
POLICY_PATH = (
    BASE_DIR / "no_stall_ai" / "no_stall" / "minis" / "meta_autoheal_optimizer" / "auto_heal_policy.json"
)

# ClarifyMini URL
CLARIFY_URL = "http://127.0.0.1:8200/commander/clarify"


def load_failed_cases(limit: int = 20, days: int = 7) -> List[Dict[str, Any]]:
    """
    Auto-Heal失敗事例を読み込む
    
    Args:
        limit: 最大読み込み件数
        days: 過去何日分を対象にするか
    
    Returns:
        失敗事例のリスト
    """
    if not ERROR_HISTORY_PATH.exists():
        logger.warning(f"[ExperienceTrainer] Error history not found: {ERROR_HISTORY_PATH}")
        return []
    
    cutoff = datetime.now() - timedelta(days=days)
    cases = []
    
    try:
        with open(ERROR_HISTORY_PATH, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    item = json.loads(line)
                    # Auto-Healが試行されていて、失敗している場合
                    if item.get("auto_heal_attempted", False) and not item.get("auto_heal_success", True):
                        # 日付チェック
                        timestamp_str = item.get("timestamp", "")
                        if timestamp_str:
                            try:
                                item_time = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
                                if item_time >= cutoff:
                                    cases.append(item)
                            except Exception:
                                # 日付パース失敗は無視して追加
                                cases.append(item)
                        else:
                            cases.append(item)
                except json.JSONDecodeError:
                    continue
        
        # 最新順にソートしてlimit件まで
        cases.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return cases[:limit]
        
    except Exception as e:
        logger.error(f"[ExperienceTrainer] Failed to load failed cases: {e}")
        return []


def clarify_failure_reason(case: Dict[str, Any]) -> str:
    """
    ClarifyMiniで失敗理由を要約
    
    Args:
        case: 失敗事例
    
    Returns:
        要約された失敗理由
    """
    error_message = case.get("error_message", "")
    error_type = case.get("error_type", "")
    auto_heal_actions = case.get("auto_heal_actions", [])
    
    # 失敗理由を組み立て
    failure_context = f"エラータイプ: {error_type}\nエラーメッセージ: {error_message[:500]}"
    
    if auto_heal_actions:
        actions_summary = "\n".join([
            f"- {action.get('step', 'unknown')}: {action.get('status', 'unknown')}"
            for action in auto_heal_actions[-3:]  # 最後の3ステップ
        ])
        failure_context += f"\n\n実行された修復アクション:\n{actions_summary}"
    
    try:
        response = requests.post(
            CLARIFY_URL,
            json={
                "text": failure_context,
                "operation": "analyze_failure"
            },
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            summary = data.get("clarified_text", "")
            if summary:
                logger.debug(f"[ExperienceTrainer] ClarifyMini summary: {summary[:100]}")
                return summary
        
        return "ClarifyMini応答なし"
        
    except requests.exceptions.ConnectionError:
        logger.debug("[ExperienceTrainer] ClarifyMini not available")
        return "ClarifyMini未接続"
    except Exception as e:
        logger.debug(f"[ExperienceTrainer] ClarifyMini連携エラー: {e}")
        return f"ClarifyMini連携エラー: {str(e)[:200]}"


def generate_improvement_rule(
    error_type: str,
    failure_reason: str,
    case: Dict[str, Any]
) -> Dict[str, Any]:
    """
    失敗理由から改善ルールを生成
    
    Args:
        error_type: エラータイプ
        failure_reason: ClarifyMiniによる失敗理由要約
        case: 失敗事例
    
    Returns:
        改善ルール
    """
    reason_lower = failure_reason.lower()
    error_lower = error_type.lower()
    
    # パターンマッチングで改善ルールを生成
    if "missing" in error_lower or "module" in error_lower or "import" in reason_lower:
        return {
            "pattern": "missing_module",
            "action": "auto_install_retry",
            "priority": "high",
            "description": "モジュール不足エラーに対して自動インストールを再試行"
        }
    
    elif "port" in error_lower or "port" in reason_lower or "address" in reason_lower:
        return {
            "pattern": "port_conflict",
            "action": "auto_port_release",
            "priority": "medium",
            "description": "ポート競合エラーに対して自動ポート解放を試行"
        }
    
    elif "file" in error_lower or "not found" in reason_lower:
        return {
            "pattern": "file_not_found",
            "action": "auto_file_create",
            "priority": "medium",
            "description": "ファイル不存在エラーに対して自動ファイル作成を試行"
        }
    
    elif "permission" in error_lower or "permission" in reason_lower:
        return {
            "pattern": "permission_denied",
            "action": "auto_permission_fix",
            "priority": "low",
            "description": "権限エラーに対して自動権限修正を試行"
        }
    
    elif "timeout" in error_lower or "timeout" in reason_lower:
        return {
            "pattern": "timeout",
            "action": "increase_timeout_retry",
            "priority": "medium",
            "description": "タイムアウトエラーに対してタイムアウト時間を延長して再試行"
        }
    
    else:
        # 汎用ルール
        return {
            "pattern": error_type or "generic_failure",
            "action": "increase_retry",
            "priority": "low",
            "description": f"汎用エラーに対してリトライ回数を増加: {failure_reason[:100]}"
        }


def analyze_failure_patterns(cases: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    失敗事例からパターンを分析
    
    Args:
        cases: 失敗事例のリスト
    
    Returns:
        パターン分析結果
    """
    if not cases:
        return {
            "total_failures": 0,
            "error_types": {},
            "common_patterns": []
        }
    
    # エラータイプ別の集計
    error_types = Counter()
    for case in cases:
        error_type = case.get("error_type", "unknown")
        error_types[error_type] += 1
    
    # 頻出パターンを抽出
    common_patterns = error_types.most_common(5)
    
    return {
        "total_failures": len(cases),
        "error_types": dict(error_types),
        "common_patterns": [{"type": t, "count": c} for t, c in common_patterns]
    }


def update_policy_with_experience(rules: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    経験学習で得たルールをポリシーに反映
    
    Args:
        rules: 改善ルールのリスト
    
    Returns:
        更新されたポリシー
    """
    # 現在のポリシーを読み込む
    if POLICY_PATH.exists():
        try:
            with open(POLICY_PATH, "r", encoding="utf-8") as f:
                policy = json.load(f)
        except Exception:
            policy = {"auto_heal_threshold": 0.7, "priority_errors": []}
    else:
        policy = {"auto_heal_threshold": 0.7, "priority_errors": []}
    
    # 優先エラーリストを更新
    priority_errors = policy.get("priority_errors", [])
    
    # 高優先度のパターンを優先エラーリストに追加
    for rule in rules:
        pattern = rule.get("pattern", "")
        priority = rule.get("priority", "low")
        
        if priority == "high" and pattern not in priority_errors:
            priority_errors.append(pattern)
            logger.info(f"[ExperienceTrainer] Added high-priority pattern: {pattern}")
    
    # 中優先度のパターンも追加（重複チェック）
    for rule in rules:
        pattern = rule.get("pattern", "")
        priority = rule.get("priority", "low")
        
        if priority == "medium" and pattern not in priority_errors:
            priority_errors.append(pattern)
    
    policy["priority_errors"] = priority_errors
    
    # 経験学習ルールを保存
    if "experience_rules" not in policy:
        policy["experience_rules"] = []
    
    # 新しいルールを追加（重複チェック）
    existing_patterns = {r.get("pattern") for r in policy["experience_rules"]}
    for rule in rules:
        if rule.get("pattern") not in existing_patterns:
            policy["experience_rules"].append({
                **rule,
                "learned_at": datetime.now().isoformat(timespec="seconds")
            })
    
    # 更新日時を記録
    policy["updated_at"] = datetime.now().isoformat(timespec="seconds")
    policy["last_experience_training"] = datetime.now().isoformat(timespec="seconds")
    
    # ポリシーを保存
    try:
        POLICY_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(POLICY_PATH, "w", encoding="utf-8") as f:
            json.dump(policy, f, ensure_ascii=False, indent=2)
        logger.info(f"[ExperienceTrainer] Policy updated with {len(rules)} new rules")
        return policy
    except Exception as e:
        logger.error(f"[ExperienceTrainer] Failed to save policy: {e}")
        return policy


def train_from_experience(limit: int = 20, days: int = 7) -> Dict[str, Any]:
    """
    経験学習を実行
    
    Args:
        limit: 最大学習事例数
        days: 過去何日分を対象にするか
    
    Returns:
        学習結果
    """
    # 失敗事例を読み込む
    cases = load_failed_cases(limit=limit, days=days)
    
    if not cases:
        return {
            "status": "no_failures",
            "message": "学習対象の失敗事例がありません",
            "cases_analyzed": 0
        }
    
    logger.info(f"[ExperienceTrainer] Analyzing {len(cases)} failure cases...")
    
    # パターン分析
    pattern_analysis = analyze_failure_patterns(cases)
    
    # 各事例から改善ルールを生成
    rules = []
    failure_reasons = []
    
    for case in cases:
        error_type = case.get("error_type", "unknown")
        
        # ClarifyMiniで失敗理由を要約
        failure_reason = clarify_failure_reason(case)
        failure_reasons.append(failure_reason)
        
        # 改善ルールを生成
        rule = generate_improvement_rule(error_type, failure_reason, case)
        rules.append(rule)
    
    # 重複を除去（同じパターンは1つだけ）
    unique_rules = {}
    for rule in rules:
        pattern = rule.get("pattern", "")
        if pattern not in unique_rules:
            unique_rules[pattern] = rule
        else:
            # 既存のルールより優先度が高い場合は更新
            existing_priority = unique_rules[pattern].get("priority", "low")
            new_priority = rule.get("priority", "low")
            priority_order = {"high": 3, "medium": 2, "low": 1}
            if priority_order.get(new_priority, 0) > priority_order.get(existing_priority, 0):
                unique_rules[pattern] = rule
    
    final_rules = list(unique_rules.values())
    
    # ポリシーを更新
    updated_policy = update_policy_with_experience(final_rules)
    
    return {
        "status": "trained",
        "cases_analyzed": len(cases),
        "new_rules": final_rules,
        "pattern_analysis": pattern_analysis,
        "updated_policy": updated_policy,
        "timestamp": datetime.now().isoformat(timespec="seconds")
    }

