"""
log_core.py
ReasoningLogMini のコアロジック：思考トレースの保存と構造定義
"""
import json
import logging
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

from .evaluation import (
    compute_core_score_v1,
    extract_reasoner_scores,
    judge_core_score_v1,
)

logger = logging.getLogger("reasoning_log_mini")

# ログディレクトリの設定
LOG_DIR = Path(__file__).resolve().parent / "reasoning_logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)


def save_reasoning_trace(trace: Dict[str, Any]) -> Optional[Path]:
    """
    思考トレースをJSONLに保存
    
    Args:
        trace: 思考トレースの辞書（mini, task, input, decision, outcome, context など）
    
    Returns:
        保存されたログファイルのPath、失敗時はNone
    """
    try:
        # 日付ベースのファイル名（例: 2025-11-29.jsonl）
        log_file = LOG_DIR / f"{datetime.now().strftime('%Y-%m-%d')}.jsonl"

        # タイムスタンプを追加したトレースレコード
        trace_record = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            **trace
        }

        # Mini Reasoner Evaluation Score v1.0 を可能な場合に付与
        extracted_scores = extract_reasoner_scores(trace_record)
        if extracted_scores:
            core_score = compute_core_score_v1(extracted_scores)
            merged_scores = {
                **extracted_scores,
                "core_score": round(core_score, 4),
            }
            trace_record["scores"] = merged_scores
            trace_record.setdefault("judgement", judge_core_score_v1(core_score))
            trace_record.setdefault("reasoner_version", "v1.0")

        # 学習ループ向けの共通フィールドを補完（既存値があれば優先）
        trace_record.setdefault("reasoning_trace", [])
        trace_record.setdefault("rules_contributed", [])
        trace_record.setdefault("fallback_used", _extract_fallback_used(trace_record))
        _ensure_context_hash(trace_record)

        # JSONL形式で追記
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(trace_record, ensure_ascii=False) + "\n")
        
        logger.debug(f"[ReasoningLogMini] Trace saved to {log_file}")
        return log_file
        
    except Exception as e:
        logger.error(f"[ReasoningLogMini] Failed to save trace: {e}")
        return None


def _extract_fallback_used(trace: Dict[str, Any]) -> bool:
    context = trace.get("context", {})
    if not isinstance(context, dict):
        return False
    return bool(
        context.get("fallback_used")
        or context.get("safe_fallback_used")
        or context.get("local_error_fallback_applied")
    )


def _ensure_context_hash(trace: Dict[str, Any]) -> None:
    input_data = trace.get("input")
    if not isinstance(input_data, dict):
        return

    if input_data.get("context_hash"):
        return

    serialized = json.dumps(input_data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    context_hash = hashlib.sha1(serialized.encode("utf-8")).hexdigest()[:12]
    input_data["context_hash"] = context_hash


def summarize_trace(trace: Dict[str, Any]) -> str:
    """
    簡易サマリー生成
    
    Args:
        trace: 思考トレースの辞書
    
    Returns:
        サマリー文字列
    """
    mini = trace.get("mini", "?")
    task = trace.get("task", "?")
    decision = trace.get("decision", "?")
    outcome = trace.get("outcome", "?")
    
    return f"[{mini}] {task} → {decision} (結果: {outcome})"


def load_reasoning_logs(date: Optional[str] = None, limit: int = 100) -> list:
    """
    指定日のログを読み込む
    
    Args:
        date: 日付文字列（YYYY-MM-DD形式）、Noneの場合は今日
        limit: 読み込む最大件数
    
    Returns:
        ログレコードのリスト
    """
    try:
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")
        
        log_file = LOG_DIR / f"{date}.jsonl"
        
        if not log_file.exists():
            return []
        
        records = []
        with open(log_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    try:
                        records.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
        
        # 最新のlimit件を返す
        return records[-limit:] if len(records) > limit else records
        
    except Exception as e:
        logger.error(f"[ReasoningLogMini] Failed to load logs: {e}")
        return []

