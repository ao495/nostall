"""patch_core.py - ログ分析＋ルール生成"""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List

MICRO_LOG = Path(__file__).parent.parent / "micro_core" / "micro_log.jsonl"
LIFE_PACK_FILE = Path(__file__).parent / "life_pack.json"


def analyze_logs() -> Dict[str, Any]:
    """MicroCoreの修復ログを分析して原因を分類"""
    if not MICRO_LOG.exists():
        return {"status": "no_logs", "message": "Microログが存在しません"}
    
    try:
        content = MICRO_LOG.read_text(encoding="utf-8")
        repairs = [json.loads(l) for l in content.splitlines() if l.strip()]
    except Exception as e:
        return {"status": "error", "message": f"ログ読み込みエラー: {e}"}
    
    if not repairs:
        return {"status": "no_data", "message": "修復ログがありません"}
    
    # カテゴリ分類
    categories = {
        "network_error": 0,
        "timeout": 0,
        "port_conflict": 0,
        "service_unavailable": 0,
        "connection_refused": 0,
        "unknown": 0
    }
    
    # パターンマッチング
    patterns = {
        "network_error": [
            r"(Connection|Network|Host unreachable|DNS|resolve)",
            r"(ECONNREFUSED|ENETUNREACH|EHOSTUNREACH)"
        ],
        "timeout": [
            r"(Timeout|Read timed out|timed out|timeout)",
            r"(ETIMEDOUT)"
        ],
        "port_conflict": [
            r"(port|address already in use|EADDRINUSE)",
            r"(bind.*failed|port.*occupied)"
        ],
        "service_unavailable": [
            r"(503|Service Unavailable|unavailable)",
            r"(502|Bad Gateway)"
        ],
        "connection_refused": [
            r"(Connection refused|ECONNREFUSED)",
            r"(refused.*connect)"
        ]
    }
    
    # 各修復ログを分析
    for repair in repairs:
        msg = json.dumps(repair).lower()
        matched = False
        
        for cat, pat_list in patterns.items():
            for pat in pat_list:
                if re.search(pat, msg, re.IGNORECASE):
                    categories[cat] += 1
                    matched = True
                    break
            if matched:
                break
        
        if not matched:
            categories["unknown"] += 1
    
    # 統計計算
    total = sum(categories.values())
    ratios = {
        k: round(v / total * 100, 2) if total else 0 
        for k, v in categories.items()
    }
    
    # 保存用ルール
    rule = {
        "timestamp": datetime.now().isoformat(),
        "total_repairs": total,
        "patterns": categories,
        "ratios": ratios,
        "sample_size": len(repairs)
    }
    
    # LifePackに保存
    save_life_pack(rule)
    
    return {
        "status": "ok",
        "analysis": rule
    }


def save_life_pack(rule: Dict[str, Any]):
    """分析結果をLifePackに保存"""
    existing = []
    if LIFE_PACK_FILE.exists():
        try:
            content = LIFE_PACK_FILE.read_text(encoding="utf-8")
            existing = json.loads(content)
        except Exception:
            existing = []
    
    existing.append(rule)
    
    # 最新100件まで保持
    existing = existing[-100:]
    
    LIFE_PACK_FILE.parent.mkdir(parents=True, exist_ok=True)
    LIFE_PACK_FILE.write_text(
        json.dumps(existing, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

