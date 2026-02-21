# ExperienceCurveスコア確認エンドポイント
# commander.py の 3149行目（@app.post("/zero_token/loop")の前）に追加

@app.get("/experience_curve/scores")
async def get_experience_curve_scores() -> Dict[str, Any]:
    """
    ExperienceCurveの現在のスコア状態を取得
    
    Returns
    -------
    Dict[str, Any]
        Miniスコア、シナジースコア、戦略スコア
    """
    if not ZERO_TOKEN_AVAILABLE or not _zero_token_router:
        raise HTTPException(
            status_code=503,
            detail="Zero-Token Router not available"
        )
    
    try:
        # ZeroTokenRouterからExperienceCurveを取得
        from .commander_zero_token import _get_experience_curve
        experience_curve = _get_experience_curve()
        
        if not experience_curve:
            return {
                "status": "error",
                "message": "ExperienceCurve not available"
            }
        
        # スコアを取得
        mini_scores = {}
        for mini_name, task_scores in experience_curve.mini_scores.items():
            mini_scores[mini_name] = dict(task_scores)
        
        synergy_scores = {}
        for (mini1, mini2), score in experience_curve.synergy_scores.items():
            key = f"{mini1} × {mini2}"
            synergy_scores[key] = float(score)
        
        strategy_scores = {}
        for strategy, task_scores in experience_curve.strategy_scores.items():
            strategy_scores[strategy] = dict(task_scores)
        
        return {
            "status": "ok",
            "mini_scores": mini_scores,
            "synergy_scores": synergy_scores,
            "strategy_scores": strategy_scores,
            "summary": {
                "total_minis": len(mini_scores),
                "total_synergies": len(synergy_scores),
                "total_strategies": len(strategy_scores),
            }
        }
    except Exception as e:
        logger.error(f"[Commander] Failed to get ExperienceCurve scores: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get ExperienceCurve scores: {str(e)}"
        )



