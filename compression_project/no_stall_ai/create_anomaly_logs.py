"""
異常ログを人工的に生成して、研究者Commanderの「過去の失敗を避ける」機能をテストする

逆再生ログに以下の異常パターンを追加：
1. 残差スパイク（residual > 0.1）
2. 低confidence（confidence < 0.65）
3. BADPattern（final_decision_quality = "bad"）
"""
import json
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent))

# ExperienceLoggerと同じパス計算
_base_dir = Path(__file__).resolve().parents[0]  # no_stall_ai
LOG_FILE = _base_dir / "logs" / "experience_curve" / "experience_log.jsonl"

# 異常Mini名（研究者Commanderが避けるべきMini）
ANOMALY_MINI_NAMES = ["ClarifyMini", "PatternDetectMini"]  # テスト用

print("=" * 60)
print("異常ログ生成スクリプト")
print("=" * 60)

# ログディレクトリを作成
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

# 既存のログを読み込む（バックアップ）
existing_logs = []
if LOG_FILE.exists():
    with open(LOG_FILE, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                try:
                    existing_logs.append(json.loads(line))
                except:
                    pass
    print(f"\n既存ログ: {len(existing_logs)}件")

# 異常ログを生成（過去1時間以内のタイムスタンプ）
now = datetime.now(timezone.utc)
anomaly_logs = []

# Case 1: 残差スパイク（residual > 0.1）
for i, mini_name in enumerate(ANOMALY_MINI_NAMES):
    task_id = f"anomaly-spike-{uuid.uuid4().hex[:8]}"
    timestamp = (now - timedelta(minutes=30 + i * 10)).isoformat()
    
    log_entry = {
        "timestamp": timestamp,
        "task_id": task_id,
        "task_summary": f"異常テスト: {mini_name}で残差スパイク発生",
        "used_minis": [mini_name],
        "integration_strategy": "weighted_majority",
        "per_mini": [
            {
                "name": mini_name,
                "confidence": 0.45,  # 低confidence
                "latency_ms": 2000,  # 高レイテンシ
                "selected": True,
                "response": {
                    "status": "ok",
                    "result": "異常テスト: 残差が急上昇しました",
                },
                "residual_score": 0.15 + i * 0.05,  # 0.15, 0.20 (スパイク)
            }
        ],
        "final_response": {
            "status": "ok",
            "result": "異常テスト結果",
        },
        "response": {
            "status": "ok",
            "result": "異常テスト結果",
        },
        "final_decision_quality": "bad",  # BADPattern
        "error": None,
    }
    anomaly_logs.append(log_entry)

# Case 2: 低confidence（confidence < 0.65）
for i, mini_name in enumerate(ANOMALY_MINI_NAMES):
    task_id = f"anomaly-low-conf-{uuid.uuid4().hex[:8]}"
    timestamp = (now - timedelta(minutes=20 + i * 5)).isoformat()
    
    log_entry = {
        "timestamp": timestamp,
        "task_id": task_id,
        "task_summary": f"異常テスト: {mini_name}で低confidence発生",
        "used_minis": [mini_name],
        "integration_strategy": "best_confidence",
        "per_mini": [
            {
                "name": mini_name,
                "confidence": 0.50 - i * 0.05,  # 0.50, 0.45 (低confidence)
                "latency_ms": 1500,
                "selected": True,
                "response": {
                    "status": "ok",
                    "result": "異常テスト: confidenceが低すぎます",
                },
                "residual_score": 0.08,  # 中程度の残差
            }
        ],
        "final_response": {
            "status": "ok",
            "result": "異常テスト結果",
        },
        "response": {
            "status": "ok",
            "result": "異常テスト結果",
        },
        "final_decision_quality": "bad",
        "error": None,
    }
    anomaly_logs.append(log_entry)

# Case 3: BADPattern（final_decision_quality = "bad"）
for i, mini_name in enumerate(ANOMALY_MINI_NAMES):
    task_id = f"anomaly-bad-pattern-{uuid.uuid4().hex[:8]}"
    timestamp = (now - timedelta(minutes=10 + i * 3)).isoformat()
    
    log_entry = {
        "timestamp": timestamp,
        "task_id": task_id,
        "task_summary": f"異常テスト: {mini_name}でBADPattern発生",
        "used_minis": [mini_name],
        "integration_strategy": "consensus",
        "per_mini": [
            {
                "name": mini_name,
                "confidence": 0.60,
                "latency_ms": 1800,
                "selected": True,
                "response": {
                    "status": "ok",
                    "result": "異常テスト: BADPatternが検出されました",
                },
                "residual_score": 0.12,  # 高残差
            }
        ],
        "final_response": {
            "status": "ok",
            "result": "異常テスト結果",
        },
        "response": {
            "status": "ok",
            "result": "異常テスト結果",
        },
        "final_decision_quality": "bad",  # BADPattern
        "error": None,
    }
    anomaly_logs.append(log_entry)

# ログを追加（既存ログ + 異常ログ）
all_logs = existing_logs + anomaly_logs

# 時系列順にソート
all_logs.sort(key=lambda x: x.get("timestamp", ""))

# 保存
with open(LOG_FILE, "w", encoding="utf-8") as f:
    for log in all_logs:
        f.write(json.dumps(log, ensure_ascii=False) + "\n")

print(f"\n異常ログ生成完了:")
print(f"  追加した異常ログ: {len(anomaly_logs)}件")
print(f"  総ログ数: {len(all_logs)}件")
print(f"\n生成された異常パターン:")
print(f"  - 残差スパイク: {len([l for l in anomaly_logs if 'spike' in l['task_id']])}件")
print(f"  - 低confidence: {len([l for l in anomaly_logs if 'low-conf' in l['task_id']])}件")
print(f"  - BADPattern: {len([l for l in anomaly_logs if 'bad-pattern' in l['task_id']])}件")
print(f"\n異常Mini名:")
for mini_name in ANOMALY_MINI_NAMES:
    count = len([l for l in anomaly_logs if any(p.get("name") == mini_name for p in l.get("per_mini", []))])
    print(f"  - {mini_name}: {count}件の異常ログ")

print("\n[SUCCESS] 異常ログの生成が完了しました")
print("  次回のテストで研究者Commanderがこれらの異常を避ける挙動が見られます")
print("=" * 60)



