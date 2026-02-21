"""
detect_core.py
ErrorDetectMini のコアロジック：エラー検知・分類・修復フロー
"""
import json
import logging
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional
from enum import Enum

logger = logging.getLogger("error_detect_mini")

# エラー履歴ログのパス
BASE_DIR = Path(__file__).parent
ERROR_HISTORY_PATH = BASE_DIR / "error_history.jsonl"

# ポリシーパス
POLICY_PATH = (
    BASE_DIR.parent.parent.parent.parent  # compression_projectまで
    / "no_stall_ai"
    / "no_stall"
    / "minis"
    / "meta_autoheal_optimizer"
    / "auto_heal_policy.json"
)


def append_error_event(event: Dict[str, Any]) -> None:
    """
    エラー + Auto-Heal結果を JSONL に1行ずつ追記
    
    Args:
        event: エラーイベントの辞書
    """
    try:
        ERROR_HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
        with ERROR_HISTORY_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
    except Exception as e:
        # ログ書き込み失敗は致命的ではないので警告のみ
        logger.debug(f"[ErrorDetectMini] Failed to append error event: {e}")

# エラータイプの定義
class ErrorType(str, Enum):
    """エラータイプの列挙"""
    MISSING_MODULE = "missing_module"
    PORT_CONFLICT = "port_conflict"
    COMMAND_NOT_FOUND = "command_not_found"
    NETWORK_TIMEOUT = "network_timeout"
    PERMISSION_DENIED = "permission_denied"
    FILE_NOT_FOUND = "file_not_found"
    CONNECTION_ERROR = "connection_error"
    JSON_DECODE_ERROR = "json_decode_error"
    UNKNOWN = "unknown"


# エラーパターン定義
ERROR_PATTERNS = {
    ErrorType.MISSING_MODULE: [
        r"ModuleNotFoundError",
        r"No module named",
        r"cannot import name",
        r"ImportError"
    ],
    ErrorType.PORT_CONFLICT: [
        r"port.*already in use",
        r"Address already in use",
        r"port.*occupied",
        r"OSError.*48"
    ],
    ErrorType.COMMAND_NOT_FOUND: [
        r"not recognized",
        r"command not found",
        r"not found.*command",
        r"'.*' is not recognized"
    ],
    ErrorType.NETWORK_TIMEOUT: [
        r"timeout",
        r"timed out",
        r"Connection.*timeout",
        r"Read.*timeout"
    ],
    ErrorType.PERMISSION_DENIED: [
        r"Permission denied",
        r"Access denied",
        r"permission.*denied",
        r"EACCES"
    ],
    ErrorType.FILE_NOT_FOUND: [
        r"FileNotFoundError",
        r"No such file or directory",
        r"cannot find.*file",
        r"file.*not found"
    ],
    ErrorType.CONNECTION_ERROR: [
        r"ConnectionError",
        r"Connection refused",
        r"Connection reset",
        r"Failed to connect"
    ],
    ErrorType.JSON_DECODE_ERROR: [
        r"JSONDecodeError",
        r"Expecting.*value",
        r"Invalid.*JSON",
        r"json.*decode"
    ]
}


def classify_error(error_message: str, traceback: Optional[str] = None) -> Dict[str, Any]:
    """
    エラーメッセージを解析してタイプを分類
    
    Args:
        error_message: エラーメッセージ
        traceback: トレースバック（オプション）
    
    Returns:
        分類結果の辞書
        - type: ErrorType
        - confidence: 信頼度（0.0-1.0）
        - matched_pattern: マッチしたパターン
        - context: 追加コンテキスト
    """
    # エラーメッセージとトレースバックを結合
    full_text = error_message
    if traceback:
        full_text += "\n" + traceback
    
    full_text_lower = full_text.lower()
    
    # 各パターンでマッチング
    matches = []
    for error_type, patterns in ERROR_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, full_text_lower, re.IGNORECASE):
                matches.append({
                    "type": error_type,
                    "pattern": pattern,
                    "confidence": 0.9 if error_type != ErrorType.UNKNOWN else 0.5
                })
                break  # 1つのパターンにマッチしたら次のタイプへ
    
    # 最も信頼度の高いマッチを選択
    if matches:
        best_match = max(matches, key=lambda x: x["confidence"])
        error_type = best_match["type"]
        confidence = best_match["confidence"]
        matched_pattern = best_match["pattern"]
    else:
        error_type = ErrorType.UNKNOWN
        confidence = 0.3
        matched_pattern = None
    
    # 追加コンテキストを抽出
    context = _extract_context(full_text, error_type)
    
    return {
        "type": error_type.value,
        "confidence": confidence,
        "matched_pattern": matched_pattern,
        "context": context,
        "error_message": error_message[:500],  # 長すぎる場合は切り詰め
        "timestamp": datetime.now().isoformat(timespec="seconds")
    }


def clarify_error_meaning(error_message: str) -> str:
    """
    ClarifyMiniにエラー内容を送信して意味を要約
    
    Args:
        error_message: エラーメッセージ
    
    Returns:
        要約された意味（自然言語）
    """
    try:
        import requests
        
        # Commander経由でClarifyMiniを呼び出す
        clarify_url = "http://127.0.0.1:8200/commander/clarify"
        clarify_payload = {
            "text": f"エラー分析: {error_message[:500]}",
            "operation": "explain"
        }
        
        response = requests.post(clarify_url, json=clarify_payload, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            # clarified_textまたはsummaryを取得
            meaning = data.get("clarified_text") or data.get("summary", "")
            if meaning:
                return meaning[:500]  # 長すぎる場合は切り詰め
            return "ClarifyMini応答あり（要約なし）"
        else:
            return f"ClarifyMini応答エラー: {response.status_code}"
            
    except requests.exceptions.ConnectionError:
        logger.debug("[ErrorDetect] ClarifyMini not available")
        return "ClarifyMini未接続"
    except Exception as e:
        logger.debug(f"[ErrorDetect] ClarifyMini連携エラー: {e}")
        return f"ClarifyMini連携エラー: {str(e)[:200]}"


def load_policy() -> Dict[str, Any]:
    """
    Auto-Healポリシーを読み込む
    
    Returns:
        ポリシーデータ（デフォルト値含む）
    """
    if not POLICY_PATH.exists():
        # デフォルトポリシー
        return {
            "auto_heal_threshold": 0.7,
            "priority_errors": [],
            "retry_count": 1
        }
    
    try:
        with open(POLICY_PATH, "r", encoding="utf-8") as f:
            policy = json.load(f)
        logger.debug(f"[ErrorDetect] Policy loaded: threshold={policy.get('auto_heal_threshold', 0.7)}")
        return policy
    except Exception as e:
        logger.debug(f"[ErrorDetect] Failed to load policy: {e}")
        # デフォルトポリシーを返す
        return {
            "auto_heal_threshold": 0.7,
            "priority_errors": [],
            "retry_count": 1
        }


def apply_policy_to_action(error_type: str, base_risk: str = "low", requested_mode: Optional[str] = None) -> str:
    """
    ポリシーに基づいてsafe/autoを自動選択
    
    Args:
        error_type: エラータイプ
        base_risk: 基本リスクレベル（"low", "medium", "high"）
        requested_mode: リクエストで指定されたモード（オプション）
    
    Returns:
        "safe" または "auto"
    """
    # リクエストで明示的に指定されている場合はそれを優先
    if requested_mode in ["safe", "auto"]:
        return requested_mode
    
    # ポリシーを読み込む
    policy = load_policy()
    threshold = policy.get("auto_heal_threshold", 0.7)
    priority_errors = policy.get("priority_errors", [])
    
    # 優先エラーリストに含まれている場合は即Auto-Heal実行
    if error_type in priority_errors:
        logger.info(f"[ErrorDetect] Priority error detected: {error_type} → auto mode")
        return "auto"
    
    # 閾値とリスクレベルに基づいて判定
    if base_risk == "low" and threshold >= 0.7:
        # 低リスクで閾値が高い → Auto-Heal実行
        return "auto"
    elif base_risk == "medium" and threshold >= 0.8:
        # 中リスクでも閾値が非常に高い → Auto-Heal実行
        return "auto"
    else:
        # それ以外は安全モード
        return "safe"


def _extract_context(text: str, error_type: ErrorType) -> Dict[str, Any]:
    """エラーから追加コンテキストを抽出"""
    context = {}
    
    if error_type == ErrorType.MISSING_MODULE:
        # モジュール名を抽出
        match = re.search(r"(?:No module named|cannot import name) ['\"]([^'\"]+)['\"]", text, re.IGNORECASE)
        if match:
            context["module_name"] = match.group(1)
    
    elif error_type == ErrorType.PORT_CONFLICT:
        # ポート番号を抽出
        match = re.search(r"port[:\s]+(\d+)", text, re.IGNORECASE)
        if match:
            context["port"] = int(match.group(1))
    
    elif error_type == ErrorType.COMMAND_NOT_FOUND:
        # コマンド名を抽出
        match = re.search(r"['\"]([^'\"]+)['\"].*not recognized", text, re.IGNORECASE)
        if not match:
            match = re.search(r"command.*['\"]([^'\"]+)['\"]", text, re.IGNORECASE)
        if match:
            context["command"] = match.group(1)
    
    elif error_type == ErrorType.FILE_NOT_FOUND:
        # ファイルパスを抽出
        match = re.search(r"['\"]([^'\"]+\.(?:py|json|txt|log))['\"]", text, re.IGNORECASE)
        if match:
            context["file_path"] = match.group(1)
    
    return context


def generate_fix_suggestion(error_type: str, context: Dict[str, Any]) -> Dict[str, Any]:
    """
    エラータイプに基づいて修復案を生成
    
    Args:
        error_type: エラータイプ
        context: エラーコンテキスト
    
    Returns:
        修復案の辞書
        - action: 実行アクション
        - command: 実行コマンド（オプション）
        - description: 説明
        - risk_level: リスクレベル（low/medium/high）
    """
    suggestions = {
        ErrorType.MISSING_MODULE.value: {
            "action": "install_module",
            "command": f"pip install {context.get('module_name', 'missing_module')}",
            "description": f"モジュール '{context.get('module_name', 'unknown')}' をインストール",
            "risk_level": "low"
        },
        ErrorType.PORT_CONFLICT.value: {
            "action": "kill_port" if context.get("port") else "change_port",
            "command": f"lsof -ti:{context.get('port')} | xargs kill -9" if context.get("port") else None,
            "description": f"ポート {context.get('port', 'unknown')} を解放するか、別のポートを使用",
            "risk_level": "medium"
        },
        ErrorType.COMMAND_NOT_FOUND.value: {
            "action": "install_command",
            "command": f"pip install {context.get('command', 'unknown')}" if context.get("command") else None,
            "description": f"コマンド '{context.get('command', 'unknown')}' をインストールまたはPATHに追加",
            "risk_level": "low"
        },
        ErrorType.NETWORK_TIMEOUT.value: {
            "action": "retry",
            "command": None,
            "description": "ネットワークタイムアウト。リトライを試みる",
            "risk_level": "low"
        },
        ErrorType.PERMISSION_DENIED.value: {
            "action": "fix_permissions",
            "command": None,
            "description": "権限を確認して修正",
            "risk_level": "medium"
        },
        ErrorType.FILE_NOT_FOUND.value: {
            "action": "create_file" if context.get("file_path") else "check_path",
            "command": None,
            "description": f"ファイル '{context.get('file_path', 'unknown')}' のパスを確認",
            "risk_level": "low"
        },
        ErrorType.CONNECTION_ERROR.value: {
            "action": "check_service",
            "command": None,
            "description": "接続先サービスの状態を確認",
            "risk_level": "low"
        },
        ErrorType.JSON_DECODE_ERROR.value: {
            "action": "fix_json",
            "command": None,
            "description": "JSON形式を修正",
            "risk_level": "low"
        }
    }
    
    return suggestions.get(error_type, {
        "action": "manual_review",
        "command": None,
        "description": "手動で確認が必要です",
        "risk_level": "high"
    })


def execute_auto_heal(
    error_type: str,
    fix_suggestion: Dict[str, Any],
    source: str
) -> Dict[str, Any]:
    """
    Auto-Heal実行フロー
    
    Args:
        error_type: エラータイプ
        fix_suggestion: 修復案
        source: エラー発生元
    
    Returns:
        修復実行結果
    """
    import requests
    import time
    
    heal_result = {
        "status": "pending",
        "steps": [],
        "success": False,
        "latency": 0.0
    }
    
    start_time = time.time()
    
    try:
        # Step 1: ClarifyMiniでエラー意味を要約
        clarify_url = "http://127.0.0.1:8200/commander/clarify"
        clarify_payload = {
            "text": f"エラー分析: {fix_suggestion.get('description', '')}",
            "operation": "error_analysis"
        }
        
        try:
            clarify_resp = requests.post(clarify_url, json=clarify_payload, timeout=10)
            clarify_data = clarify_resp.json() if clarify_resp.status_code == 200 else {}
            meaning = clarify_data.get("clarified_text", fix_suggestion.get("description", ""))
            heal_result["steps"].append({
                "step": "clarify",
                "status": "success",
                "result": meaning[:200]
            })
        except Exception as e:
            logger.warning(f"[AutoHeal] ClarifyMini failed: {e}")
            meaning = fix_suggestion.get("description", "")
            heal_result["steps"].append({
                "step": "clarify",
                "status": "failed",
                "error": str(e)[:200]
            })
        
        # Step 2: CommitMiniで修復方針を決定
        commit_url = "http://127.0.0.1:8200/commander/commit"
        commit_payload = {
            "text": f"修復方針を決定: {meaning}。推奨アクション: {fix_suggestion.get('action', 'unknown')}",
            "operation": "generate_fix_plan"
        }
        
        try:
            commit_resp = requests.post(commit_url, json=commit_payload, timeout=15)
            commit_data = commit_resp.json() if commit_resp.status_code == 200 else {}
            fix_plan = commit_data.get("result", fix_suggestion.get("command", ""))
            heal_result["steps"].append({
                "step": "commit",
                "status": "success",
                "result": fix_plan[:200] if isinstance(fix_plan, str) else str(fix_plan)[:200]
            })
        except Exception as e:
            logger.warning(f"[AutoHeal] CommitMini failed: {e}")
            fix_plan = fix_suggestion.get("command", "")
            heal_result["steps"].append({
                "step": "commit",
                "status": "failed",
                "error": str(e)[:200]
            })
        
        # Step 3: ExecutionMiniで修復実行（安全なコマンドのみ）
        if fix_plan and fix_suggestion.get("risk_level") == "low":
            # 安全なコマンドのみ実行（pip installなど）
            safe_commands = ["pip install", "pip3 install", "python -m pip install"]
            is_safe = any(fix_plan.startswith(cmd) for cmd in safe_commands)
            
            if is_safe:
                exec_url = "http://127.0.0.1:8200/commander/exec/run"
                exec_payload = {
                    "prompt": f"実行コマンド: {fix_plan}",
                    "engine": "local",
                    "safe_mode": True
                }
                
                try:
                    exec_resp = requests.post(exec_url, json=exec_payload, timeout=30)
                    exec_data = exec_resp.json() if exec_resp.status_code == 200 else {}
                    heal_result["steps"].append({
                        "step": "execute",
                        "status": "success" if exec_resp.status_code == 200 else "failed",
                        "result": str(exec_data.get("exec_result", {}))[:200]
                    })
                    heal_result["success"] = exec_resp.status_code == 200
                except Exception as e:
                    logger.warning(f"[AutoHeal] ExecutionMini failed: {e}")
                    heal_result["steps"].append({
                        "step": "execute",
                        "status": "failed",
                        "error": str(e)[:200]
                    })
            else:
                heal_result["steps"].append({
                    "step": "execute",
                    "status": "skipped",
                    "reason": "Command not in safe list"
                })
        else:
            heal_result["steps"].append({
                "step": "execute",
                "status": "skipped",
                "reason": f"Risk level: {fix_suggestion.get('risk_level')}"
            })
        
        # Step 4: MetaAuditMiniで評価（簡易版）
        try:
            audit_url = "http://127.0.0.1:8408/audit/save_calibration"
            requests.post(audit_url, json={}, timeout=5)  # 簡易的な記録
            heal_result["steps"].append({
                "step": "audit",
                "status": "success"
            })
        except Exception as e:
            logger.debug(f"[AutoHeal] MetaAuditMini skipped: {e}")
            heal_result["steps"].append({
                "step": "audit",
                "status": "skipped"
            })
        
        heal_result["status"] = "completed"
        
    except Exception as e:
        logger.error(f"[AutoHeal] Auto-heal failed: {e}", exc_info=True)
        heal_result["status"] = "failed"
        heal_result["error"] = str(e)[:200]
    
    heal_result["latency"] = round(time.time() - start_time, 2)
    return heal_result


def process_error_report(
    source: str,
    error: str,
    traceback: Optional[str] = None,
    mode: Optional[str] = None
) -> Dict[str, Any]:
    """
    エラーレポートを処理
    
    Args:
        source: エラー発生元（例: "Commander", "ClarifyMini"）
        error: エラーメッセージ
        traceback: トレースバック
        mode: 処理モード（"safe": 検知のみ、"auto": 自動修復、None: ポリシーに基づいて自動選択）
    
    Returns:
        処理結果の辞書
    """
    # エラー分類
    classification = classify_error(error, traceback)
    
    # ClarifyMiniでエラーの意味を要約
    clarified_meaning = clarify_error_meaning(error)
    
    # 修復案生成
    fix_suggestion = generate_fix_suggestion(
        classification["type"],
        classification["context"]
    )
    
    # ポリシーに基づいてモードを自動選択（modeが指定されていない場合）
    if mode is None:
        mode = apply_policy_to_action(
            error_type=classification["type"],
            base_risk=fix_suggestion.get("risk_level", "low"),
            requested_mode=None
        )
        logger.info(
            f"[ErrorDetect] Policy-based mode selection: "
            f"error_type={classification['type']}, mode={mode}, "
            f"threshold={load_policy().get('auto_heal_threshold', 0.7)}"
        )
    else:
        # 明示的に指定されている場合はそのまま使用
        logger.debug(f"[ErrorDetect] Mode explicitly set: {mode}")
    
    result = {
        "status": "detected",
        "source": source,
        "classification": classification,
        "fix_suggestion": fix_suggestion,
        "mode": mode,
        "policy_applied": mode is None,  # ポリシーが適用されたかどうか
        "timestamp": datetime.now().isoformat(timespec="seconds")
    }
    
    logger.info(
        f"[ErrorDetect] Error detected: type={classification['type']}, "
        f"source={source}, mode={mode}, action={fix_suggestion['action']}"
    )
    
    # Autoモードの場合は自動修復を実行
    auto_heal_attempted = False
    auto_heal_success = False
    auto_heal_actions = []
    auto_heal_latency_ms = None
    heal_result = None
    
    if mode == "auto" and fix_suggestion["risk_level"] in ["low", "medium"]:
        auto_heal_attempted = True
        heal_result = execute_auto_heal(
            classification["type"],
            fix_suggestion,
            source
        )
        auto_heal_success = heal_result.get("success", False)
        auto_heal_actions = [step.get("result", "") for step in heal_result.get("steps", []) if step.get("result")]
        auto_heal_latency_ms = heal_result.get("latency", 0.0) * 1000  # 秒をミリ秒に変換
        
        result["auto_heal"] = heal_result
        result["status"] = "healed" if auto_heal_success else "heal_failed"
    
    # エラーイベントを履歴に保存
    event = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "source": source,
        "mode": mode,
        "error_message": error[:2000],  # 長すぎる場合はカット
        "traceback": (traceback[:2000] if traceback else ""),  # 長すぎる場合はカット
        "error_type": classification["type"],
        "clarified_meaning": clarified_meaning,  # ClarifyMiniによる要約
        "suggestion": fix_suggestion,
        "auto_heal_attempted": auto_heal_attempted,
        "auto_heal_success": auto_heal_success,
        "auto_heal_actions": auto_heal_actions,
        "auto_heal_latency_ms": round(auto_heal_latency_ms, 1) if auto_heal_latency_ms else None,
    }
    append_error_event(event)
    
    # 結果にも要約を追加
    result["clarified_meaning"] = clarified_meaning
    
    return result

