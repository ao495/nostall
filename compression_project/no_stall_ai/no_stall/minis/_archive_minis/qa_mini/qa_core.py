"""qa_core.py - 品質分析ロジック（統合スコアリング + レポート生成）"""

import requests
import statistics
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any

STRESS_URL = "http://127.0.0.1:8403/summary"
PATCH_URL = "http://127.0.0.1:8404/statistics"

REPORT_PATH = Path(__file__).parent / "qa_report.json"


def gather_data() -> Dict[str, Any]:
    """StressHarness & PatchMini から統合データを取得"""
    stress = {}
    patch = {}
    
    try:
        resp = requests.get(STRESS_URL, timeout=5)
        if resp.status_code == 200:
            stress = resp.json()
        else:
            stress = {"status": "error", "message": f"HTTP {resp.status_code}"}
    except Exception as e:
        stress = {"status": "error", "message": str(e)}
    
    try:
        resp = requests.get(PATCH_URL, timeout=5)
        if resp.status_code == 200:
            patch = resp.json()
        else:
            patch = {"status": "error", "message": f"HTTP {resp.status_code}"}
    except Exception as e:
        patch = {"status": "error", "message": str(e)}
    
    return {"stress": stress, "patch": patch}


def compute_quality_score(stress: Dict[str, Any], patch: Dict[str, Any]) -> float:
    """統合スコア計算（0〜100）"""
    # StressHarnessデータ
    uptime = stress.get("uptime_percent", 0) or 0
    durability = stress.get("durability_score", 0) or 0
    restarts = stress.get("restart_count", 0) or 0
    
    # PatchMiniデータ
    patch_stats = patch.get("statistics", {})
    total_entries = patch_stats.get("total_entries", 0) or 0
    most_common = patch_stats.get("most_common", {})
    most_common_count = most_common.get("count", 0) if most_common else 0
    
    # 学習深度（LifePackエントリ数、最大10ポイント）
    learning_depth = min(total_entries, 10)
    
    # スコア計算
    # - アップタイム: 40%
    # - 耐久スコア: 40%
    # - 学習深度: 最大20ポイント（10エントリで満点）
    # - 再起動ペナルティ: 1回につき2ポイント減点
    score = (
        (uptime * 0.4)
        + (durability * 0.4)
        + (learning_depth * 2)
        - (restarts * 2)
    )
    
    return round(max(0, min(100, score)), 2)


def build_report() -> Dict[str, Any]:
    """品質保証レポート生成"""
    data = gather_data()
    stress = data["stress"]
    patch = data["patch"]
    
    # エラーチェック
    if stress.get("status") == "error" and patch.get("status") == "error":
        return {
            "status": "error",
            "message": "StressHarnessとPatchMiniの両方に接続できません",
            "timestamp": datetime.now().isoformat()
        }
    
    # データ取得
    uptime_percent = stress.get("uptime_percent") if stress.get("status") == "ok" else None
    avg_latency_ms = stress.get("avg_latency_ms") if stress.get("status") == "ok" else None
    durability_score = stress.get("durability_score") if stress.get("status") == "ok" else None
    repair_count = stress.get("repair_count", 0) if stress.get("status") == "ok" else 0
    restart_count = stress.get("restart_count", 0) if stress.get("status") == "ok" else 0
    
    patch_stats = patch.get("statistics", {}) if patch.get("status") == "ok" else {}
    most_common = patch_stats.get("most_common", {})
    top_issue_category = most_common.get("category") if most_common else None
    learning_depth = patch_stats.get("total_entries", 0) or 0
    
    # 品質スコア計算
    score = compute_quality_score(stress, patch)
    
    # レポート構築
    report = {
        "timestamp": datetime.now().isoformat(),
        "uptime_percent": uptime_percent,
        "avg_latency_ms": avg_latency_ms,
        "durability_score": durability_score,
        "repair_count": repair_count,
        "restart_count": restart_count,
        "top_issue_category": top_issue_category,
        "learning_depth": learning_depth,
        "overall_quality_score": score,
        "data_sources": {
            "stress_harness_available": stress.get("status") == "ok",
            "patch_mini_available": patch.get("status") == "ok"
        }
    }
    
    # レポート保存
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    
    return report


def get_latest_report() -> Dict[str, Any]:
    """保存済みの最新レポートを取得"""
    if not REPORT_PATH.exists():
        return {"status": "no_report", "message": "レポートがまだ生成されていません"}
    
    try:
        import json
        content = REPORT_PATH.read_text(encoding="utf-8")
        return json.loads(content)
    except Exception as e:
        return {"status": "error", "message": f"レポート読み込みエラー: {e}"}

