"""
service.py
ReasoningLogMini - FastAPI サーバー

Commanderなどから思考トレースを受け取って外部JSONLに記録する
"""
import sys
import logging
from pathlib import Path
from typing import Dict, Any, Optional

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel
from datetime import datetime

# 相対インポートを絶対インポートに変更
try:
    from .log_core import save_reasoning_trace, summarize_trace, load_reasoning_logs
except ImportError:
    from no_stall.minis.reasoning_log_mini.log_core import save_reasoning_trace, summarize_trace, load_reasoning_logs

# Evolution Logger のインポート
try:
    from ...utils.evolution_logger import load_events
    EVOLUTION_LOGGER_AVAILABLE = True
except ImportError:
    try:
        from no_stall_ai.no_stall.utils.evolution_logger import load_events
        EVOLUTION_LOGGER_AVAILABLE = True
    except ImportError:
        EVOLUTION_LOGGER_AVAILABLE = False

logger = logging.getLogger("reasoning_log_mini")
logger.setLevel(logging.INFO)

app = FastAPI(title="ReasoningLogMini", version="1.0")


class ReasoningTrace(BaseModel):
    """思考トレースのリクエストモデル"""
    mini: str
    task: str
    input: Any = None
    decision: Optional[str] = None
    outcome: Optional[str] = None
    context: Optional[Dict[str, Any]] = None


@app.post("/reasoning/log")
async def log_reasoning(request: Request):
    """
    Commanderなどから思考トレースを受け取って保存
    
    リクエストボディ例:
    {
        "mini": "ClarifyMini",
        "task": "adaptive_audit_check",
        "input": "Adaptive αの最新プロファイルを解析",
        "decision": "俊敏型モードを維持",
        "outcome": "success_rate +5.4%",
        "context": {
            "prev_alpha": 0.45,
            "threshold": 70.0,
            "auto_mode": true
        }
    }
    """
    try:
        data = await request.json()
        
        # 必須フィールドのチェック
        if "mini" not in data or "task" not in data:
            raise HTTPException(
                status_code=400,
                detail="'mini' and 'task' are required fields"
            )
        
        # ログ保存
        log_file = save_reasoning_trace(data)
        
        if log_file is None:
            raise HTTPException(
                status_code=500,
                detail="Failed to save reasoning trace"
            )
        
        # サマリー生成
        summary = summarize_trace(data)
        
        logger.info(f"[ReasoningLogMini] {summary}")
        
        return {
            "status": "ok",
            "summary": summary,
            "log_file": str(log_file)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[ReasoningLogMini] Error in log_reasoning: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )


@app.get("/reasoning/logs")
async def get_reasoning_logs(date: Optional[str] = None, limit: int = 100):
    """
    指定日のログを取得
    
    Query Parameters:
        date: 日付文字列（YYYY-MM-DD形式）、省略時は今日
        limit: 取得件数（デフォルト: 100）
    """
    try:
        records = load_reasoning_logs(date=date, limit=limit)
        return {
            "status": "ok",
            "count": len(records),
            "logs": records
        }
    except Exception as e:
        logger.error(f"[ReasoningLogMini] Error in get_reasoning_logs: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )


@app.get("/reasoning/health")
async def health_check():
    """ヘルスチェック"""
    return {
        "status": "ok",
        "service": "ReasoningLogMini",
        "version": "1.0"
    }


def summarize_recovery_events(limit_hours: Optional[int] = None) -> Dict[str, Any]:
    """
    復旧イベントを集計する。
    
    Parameters
    ----------
    limit_hours : Optional[int]
        集計対象の時間範囲（時間単位）、None の場合は全期間
    
    Returns
    -------
    Dict[str, Any]
        集計結果
    """
    if not EVOLUTION_LOGGER_AVAILABLE:
        return {
            "error": "evolution_logger not available"
        }
    
    from collections import Counter
    
    try:
        # evolution_memory.jsonl からイベントを読み込む
        events = load_events(hours=limit_hours) if limit_hours is not None else load_events()
        
        mini_down_count = Counter()
        mini_restart_count = Counter()
        port_cleanup_count = Counter()
        fin_wait_cleanup_count = Counter()
        errors_by_mini = Counter()
        
        for ev in events:
            event_type = ev.get("event_type", "")
            src = ev.get("src", "")
            dst = ev.get("dst", "")
            
            # mini 名を取得（dst または ev から直接取得）
            # evolution_logger は meta を record に直接マージするため
            mini = dst or ev.get("mini", "UNKNOWN")
            
            if event_type == "mini_down":
                mini_down_count[mini] += 1
            elif event_type == "mini_restart":
                mini_restart_count[mini] += 1
            elif event_type == "port_cleanup":
                port_cleanup_count[mini] += 1
            elif event_type == "fin_wait_cleanup":
                fin_wait_cleanup_count[src] += 1
            elif event_type and event_type.endswith("_error"):
                errors_by_mini[mini] += 1
        
        # Counter → 普通の dict に変換
        def to_dict(c: Counter) -> Dict[str, int]:
            return {k: int(v) for k, v in c.items()}
        
        return {
            "status": "ok",
            "mini_down": to_dict(mini_down_count),
            "mini_restart": to_dict(mini_restart_count),
            "port_cleanup": to_dict(port_cleanup_count),
            "fin_wait_cleanup": to_dict(fin_wait_cleanup_count),
            "errors": to_dict(errors_by_mini),
            "total_events": len(events),
        }
    except Exception as e:
        logger.error(f"[ReasoningLogMini] Error in summarize_recovery_events: {e}")
        return {
            "status": "error",
            "error": str(e)
        }


@app.get("/recovery/summary")
async def recovery_summary(limit_hours: Optional[int] = None):
    """
    復旧イベントの集計を返す。
    
    Query Parameters:
        limit_hours: 集計対象の時間範囲（時間単位）、省略時は全期間
    
    Returns:
        {
            "status": "ok",
            "mini_down": {"MiniName": count, ...},
            "mini_restart": {"MiniName": count, ...},
            "port_cleanup": {"MiniName": count, ...},
            "fin_wait_cleanup": {"PortWatchCore": count, ...},
            "errors": {"MiniName": count, ...},
            "total_events": int
        }
    """
    return summarize_recovery_events(limit_hours=limit_hours)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8310)

