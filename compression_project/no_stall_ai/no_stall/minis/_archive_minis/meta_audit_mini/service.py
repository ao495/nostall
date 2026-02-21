"""service.py - FastAPI監査API"""

from fastapi import FastAPI, Query
from .audit_core import (
    compute_anomalies,
    record_audit,
    get_audit_history,
    get_resilience_timeline,
    save_calibration_profile,
    load_calibration_profile
)
from .policy_manager import get_policy_manager

app = FastAPI(title="MetaAuditMini", version="0.1")


@app.get("/audit/status")
def audit_status():
    """全Miniの監査ステータス取得"""
    data = compute_anomalies()
    record_audit(data)
    
    # ポリシー違反チェック
    policy_manager = get_policy_manager()
    violations = []
    
    for category in ["nano", "micro", "guard", "patch"]:
        if category in data:
            violation = policy_manager.check_violation(category, data[category])
            if violation:
                violations.append({
                    "category": category,
                    "message": violation
                })
    
    if violations:
        data["policy_violations"] = violations
    
    return {"status": "ok", "audit": data}


@app.get("/audit/history")
def audit_history(count: int = Query(10, ge=1, le=100)):
    """監査履歴を取得"""
    history = get_audit_history(count)
    return {"status": "ok", "history": history}


@app.get("/audit/policy")
def get_policy():
    """現在のポリシーを取得"""
    policy_manager = get_policy_manager()
    return {"status": "ok", "policies": policy_manager.policies}


@app.post("/audit/policy")
def update_policy(
    category: str = Query(..., description="ポリシーカテゴリ"),
    key: str = Query(..., description="ポリシーキー"),
    value: str = Query(..., description="ポリシー値")
):
    """ポリシーを更新"""
    policy_manager = get_policy_manager()
    
    # 値の型変換を試みる
    try:
        if value.lower() in ["true", "false"]:
            value = value.lower() == "true"
        elif value.isdigit():
            value = int(value)
        elif "." in value and value.replace(".", "").isdigit():
            value = float(value)
    except Exception:
        pass
    
    policy_manager.update_policy(category, key, value)
    return {"status": "ok", "message": f"Policy {category}.{key} updated to {value}"}


@app.get("/meta_audit/report/pdf")
def generate_pdf_report():
    """ARCヘルスレポートPDF生成"""
    from .audit_core import generate_arc_health_pdf
    result = generate_arc_health_pdf()
    return result


@app.get("/meta_audit/timeline")
def resilience_timeline(limit: int = Query(50, ge=1, le=1000)):
    """最新のResilience Timelineを取得"""
    return get_resilience_timeline(limit=limit)


@app.get("/audit/calibration")
def get_calibration():
    """保存された校正プロファイルを取得"""
    profile = load_calibration_profile()
    return {"status": "ok", "calibration": profile}


@app.post("/audit/save_calibration")
def save_calibration(request: Optional[Dict[str, Any]] = Body(None)):
    """Adaptive成功率に基づいて校正プロファイルを保存（α値の指定も可能）"""
    from .audit_core import save_calibration_profile
    
    # リクエストボディからα値とmanualフラグを取得（オプション）
    alpha = None
    manual = False
    if request and isinstance(request, dict):
        alpha = request.get("alpha")
        manual = request.get("manual", False)
    
    profile = save_calibration_profile(alpha=alpha, manual=manual)
    return {"status": "ok", "calibration": profile}

