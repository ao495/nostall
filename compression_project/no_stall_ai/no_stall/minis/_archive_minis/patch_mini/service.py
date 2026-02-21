"""service.py - FastAPIインターフェース"""

from fastapi import FastAPI, Query, Body
from .patch_core import analyze_logs
from .life_pack import load_life_pack, get_preventive_rules, get_latest_analysis, get_statistics

app = FastAPI(title="PatchMini", version="0.1")


@app.get("/analyze")
def analyze():
    """修復ログを分析して原因を分類"""
    return analyze_logs()


@app.get("/life_pack")
def get_life_pack(count: int = Query(10, ge=1, le=100)):
    """LifePackのエントリを取得（最新N件）"""
    entries = load_life_pack()
    return {
        "status": "ok",
        "entries": entries[-count:] if entries else [],
        "total": len(entries)
    }


@app.get("/rules")
def rules():
    """再発防止ルール（頻度順）を取得"""
    return {
        "status": "ok",
        "preventive_rules": get_preventive_rules()
    }


@app.get("/statistics")
def statistics():
    """LifePack全体の統計を取得"""
    return {
        "status": "ok",
        "statistics": get_statistics()
    }


@app.get("/latest")
def latest(count: int = Query(5, ge=1, le=20)):
    """最新の分析結果を取得"""
    return {
        "status": "ok",
        "latest_analysis": get_latest_analysis(count)
    }


@app.post("/learn")
def learn(
    category: str = Body(..., description="学習カテゴリ"),
    example: str = Body(..., description="学習サンプル"),
    score: float = Body(0.0, description="スコア"),
    attempt: int = Body(1, description="試行回数"),
    engine: str = Body("unknown", description="エンジン名"),
    prompt_preview: str = Body("", description="プロンプトプレビュー"),
    mode: Optional[str] = Body(None, description="学習モード（external_reason等）"),
    reasoning_code: Optional[str] = Body(None, description="外部推論コード（mode=external_reason時）"),
    verification: Optional[Dict[str, Any]] = Body(None, description="検証結果（mode=external_reason時）")
):
    """ReflectMiniからのフィードバック学習を受け取る"""
    from datetime import datetime
    import json
    from pathlib import Path
    
    # 学習データを記録
    learn_data = {
        "timestamp": datetime.now().isoformat(),
        "category": category,
        "example": example[:1000],  # 長すぎる場合は切り詰め
        "score": score,
        "attempt": attempt,
        "engine": engine,
        "prompt_preview": prompt_preview,
        "mode": mode
    }
    
    # 学習ログに記録（将来の分析用）
    learn_log_path = Path(__file__).parent / "learn_log.jsonl"
    learn_log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(learn_log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(learn_data, ensure_ascii=False) + "\n")
    
    # 外部推論モードで成功した場合はLifePackに保存
    if mode == "external_reason" and reasoning_code and verification:
        success = verification.get("passed", False)
        if success and score >= 70.0:  # 成功かつ高スコアの場合のみ保存
            from .life_pack import store_external_code
            prompt = prompt_preview or example[:200]
            store_external_code(
                prompt=prompt,
                reasoning_code=reasoning_code,
                score=score,
                verification=verification
            )
    
    return {
        "status": "ok",
        "message": "Learning data recorded",
        "learned": learn_data
    }


@app.post("/lifepack/search_external")
def search_external(data: Dict[str, Any] = Body(...)):
    """外部推論コードを検索"""
    from .life_pack import search_external_code
    
    query = data.get("prompt", "")
    top_k = data.get("top_k", 3)
    min_score = data.get("min_score", 0.3)
    
    if not query:
        return {
            "status": "error",
            "message": "prompt is required"
        }
    
    matches = search_external_code(query, top_k=top_k, min_score=min_score)
    
    return {
        "status": "ok",
        "matches": matches,
        "count": len(matches)
    }


@app.post("/lifepack/store_external")
def store_external(data: Dict[str, Any] = Body(...)):
    """成功した外部推論コードをLifePackに保存"""
    from .life_pack import store_external_code
    
    prompt = data.get("prompt", "")
    reasoning_code = data.get("reasoning_code", "")
    score = data.get("score", 0.0)
    verification = data.get("verification", {})
    
    if not prompt or not reasoning_code:
        return {
            "status": "error",
            "message": "prompt and reasoning_code are required"
        }
    
    entry = store_external_code(
        prompt=prompt,
        reasoning_code=reasoning_code,
        score=score,
        verification=verification
    )
    
    return {
        "status": "ok",
        "message": "External code stored in LifePack",
        "entry": entry
    }

