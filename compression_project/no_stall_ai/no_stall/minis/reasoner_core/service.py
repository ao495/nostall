"""
service.py
Mini Reasoner Core - FastAPI service
"""
import logging
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

try:
    from .daily_report import generate_daily_report
    from .pipeline import run_and_log
    from .schema import MiniReasonerInput
except ImportError:
    from no_stall.minis.reasoner_core.daily_report import generate_daily_report
    from no_stall.minis.reasoner_core.pipeline import run_and_log
    from no_stall.minis.reasoner_core.schema import MiniReasonerInput


logger = logging.getLogger("reasoner_core")
logger.setLevel(logging.INFO)

app = FastAPI(title="MiniReasonerCore", version="1.0.0")


@app.get("/health")
async def health() -> Dict[str, Any]:
    return {"status": "ok", "service": "MiniReasonerCore", "version": "1.0.0"}


@app.post("/reasoner/run")
async def reasoner_run(request: MiniReasonerInput) -> Dict[str, Any]:
    try:
        payload = request.model_dump()
        pipeline_result = run_and_log(payload)
        return {"status": "ok", **pipeline_result}
    except Exception as exc:
        logger.exception("[MiniReasonerCore] run failed: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/reasoner/report/daily")
async def reasoner_daily_report(date: Optional[str] = None, days: int = 1) -> Dict[str, Any]:
    try:
        report = generate_daily_report(date=date, days=days)
        return {"status": "ok", "report": report}
    except Exception as exc:
        logger.exception("[MiniReasonerCore] daily report failed: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8320)
