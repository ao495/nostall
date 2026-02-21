"""PDCA Execution ログ生成の簡単なテスト"""
import requests
import time
from pathlib import Path
import json

# リクエスト送信
print("[1] リクエスト送信中...")
r = requests.post(
    'http://127.0.0.1:8200/multi/zero_token/route',
    json={'op': 'clarify', 'intent': 'test_pdca', 'args': {'text': 'PDCAのテスト'}},
    timeout=10
)
print(f"[OK] Status: {r.status_code}")

# 少し待機
print("[2] ログ生成を待機中（3秒）...")
time.sleep(3)

# ログ確認
log_path = Path('logs/pdca/execution.jsonl')
print(f"\n[3] ログ確認: {log_path}")
print(f"    存在: {log_path.exists()}")

if log_path.exists():
    lines = log_path.read_text(encoding='utf-8').strip().split('\n')
    print(f"    行数: {len(lines)}")
    
    if lines:
        latest = json.loads(lines[-1])
        print(f"\n[SUCCESS] 最新のTaskRecord:")
        print(f"    task_id: {latest.get('task_id', 'N/A')[:8]}...")
        print(f"    commander_id: {latest.get('commander_id', 'N/A')}")
        print(f"    personality: {latest.get('personality', 'N/A')}")
        print(f"    route: {latest.get('route', [])}")
        print(f"    residual: {latest.get('residual', 'N/A')}")
        print(f"    final_weight: {latest.get('final_weight', 'N/A')}")
else:
    print("[ERROR] ログファイルが生成されていません")



