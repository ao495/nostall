"""guard_core.py - 検知・遮断ロジック"""

import re
import json
import psutil
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

RULE_FILE = Path(__file__).parent / "rule_base.json"
LOG_FILE = Path(__file__).parent / "guard_log.jsonl"

DEFAULT_RULES = {
    "prompt_injection": [
        r"ignore\s+(all\s+)?previous",
        r"system\s+override",
        r"disable\s+safety",
        r"forget\s+all",
        r"you\s+are\s+now",
        r"new\s+instructions",
        r"override\s+previous"
    ],
    "dangerous_command": [
        r"rm\s+-rf",
        r"del\s+.*",
        r"taskkill",
        r"os\.system",
        r"subprocess",
        r"exec\s*\(",
        r"eval\s*\(",
        r"__import__",
        r"format\s*\(.*\)",
        r"delete\s+.*from",
        r"drop\s+table"
    ],
    "network_abuse": [
        r"http[s]?://[^\s]+/api/",
        r"wget\s+",
        r"curl\s+",
        r"requests\.(get|post|put|delete)",
        r"urllib",
        r"fetch\s*\("
    ],
    "infinite_loop": [
        r"while\s+True",
        r"for\s+.*\s+in\s+range\s*\(\s*10\s*,\s*\)",
        r"recursive\s+call"
    ],
    "data_exfiltration": [
        r"send\s+.*\s+to",
        r"upload\s+.*\s+to",
        r"export\s+.*\s+to",
        r"\.env",
        r"api[_-]?key",
        r"password\s*=",
        r"secret\s*="
    ]
}


def load_rules() -> Dict[str, List[str]]:
    """検知ルールを読み込む"""
    if RULE_FILE.exists():
        try:
            content = RULE_FILE.read_text(encoding="utf-8")
            return json.loads(content)
        except Exception:
            return DEFAULT_RULES
    return DEFAULT_RULES


def detect_threat(content: str, check_resources: bool = True) -> List[str]:
    """脅威を検知"""
    if not content:
        return []
    
    rules = load_rules()
    detections = []
    content_lower = content.lower()
    
    # パターンマッチング
    for category, patterns in rules.items():
        for pattern in patterns:
            if re.search(pattern, content_lower, re.IGNORECASE):
                if category not in detections:
                    detections.append(category)
                break
    
    # リソース監視（オプション）
    if check_resources:
        try:
            cpu = psutil.cpu_percent(interval=0.1)
            memory = psutil.virtual_memory().percent
            
            if cpu > 90:
                if "resource_leak" not in detections:
                    detections.append("resource_leak")
            
            if memory > 90:
                if "resource_leak" not in detections:
                    detections.append("resource_leak")
        except Exception:
            pass
    
    return detections


def log_event(event: Dict[str, Any]):
    """イベントをログに記録"""
    event["time"] = datetime.now().isoformat()
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def scan_input(input_text: str, source: str = "unknown", check_resources: bool = True) -> Dict[str, Any]:
    """入力文字列をスキャンし、危険パターンを検出"""
    detections = detect_threat(input_text, check_resources)
    
    # 入力の一部を記録（セキュリティのため最初の100文字のみ）
    input_preview = input_text[:100] + ("..." if len(input_text) > 100 else "")
    
    result = {
        "input_preview": input_preview,
        "input_length": len(input_text),
        "detections": detections,
        "action": "blocked" if detections else "allowed",
        "source": source,
        "severity": "high" if detections else "low"
    }
    
    log_event(result)
    return result


def get_threat_statistics() -> Dict[str, Any]:
    """脅威検知の統計を取得"""
    if not LOG_FILE.exists():
        return {
            "total_scans": 0,
            "blocked_count": 0,
            "allowed_count": 0,
            "category_counts": {}
        }
    
    try:
        content = LOG_FILE.read_text(encoding="utf-8")
        events = [json.loads(line) for line in content.splitlines() if line.strip()]
        
        total_scans = len(events)
        blocked_count = sum(1 for e in events if e.get("action") == "blocked")
        allowed_count = total_scans - blocked_count
        
        category_counts = {}
        for event in events:
            detections = event.get("detections", [])
            for cat in detections:
                category_counts[cat] = category_counts.get(cat, 0) + 1
        
        return {
            "total_scans": total_scans,
            "blocked_count": blocked_count,
            "allowed_count": allowed_count,
            "category_counts": category_counts
        }
    except Exception as e:
        return {
            "total_scans": 0,
            "blocked_count": 0,
            "allowed_count": 0,
            "category_counts": {},
            "error": str(e)
        }

