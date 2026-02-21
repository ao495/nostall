"""
意図的刺激投入スクリプト
- failure → recover を1回だけ踏ませる
- Clarifyに制約条件を付与
"""
import requests
import json
import time

def inject_stimulus():
    """意図的刺激を1回だけ投入"""
    base_url = "http://localhost:8200"
    
    print("\n=== [意図的刺激投入] ===")
    
    # 刺激①: failure → recover を1回だけ踏ませる
    # 制約過多 → 失敗 → Clarifyで条件緩和 → 成功
    print("\n[刺激①] failure → recover を1回だけ踏ませる")
    print("  制約過多のリクエストを送信...")
    
    failure_request = {
        "op": "clarify",
        "intent": "stimulus_failure_recover",
        "text": "This is a very complex task that requires multiple steps and careful consideration. Please clarify the approach.",
        "args": {
            "priority": "high",
            "constraints": {
                "max_length": 10,  # 制約過多（失敗を誘発）
                "time_limit": 1,  # 1秒制限（失敗を誘発）
                "strict_mode": True
            },
            "include_history": True,
            "detailed": True
        }
    }
    
    try:
        response = requests.post(
            f"{base_url}/multi/zero_token/route",
            json=failure_request,
            timeout=15
        )
        if response.status_code == 200:
            print("  [OK] failure → recover 刺激を投入")
        else:
            print(f"  [警告] ステータスコード: {response.status_code}")
    except Exception as e:
        print(f"  [エラー] {e}")
    
    time.sleep(2)
    
    # 刺激②: Clarifyに制約条件を付与（新しい枝を作る）
    print("\n[刺激②] Clarifyに制約条件を付与")
    print("  新しい制約パターンを送信...")
    
    constraint_request = {
        "op": "clarify",
        "intent": "stimulus_constrained_clarify",
        "text": "Please clarify this statement with specific constraints.",
        "args": {
            "priority": "high",
            "constraints": {
                "max_length": 100,
                "min_length": 20,
                "format": "structured"
            },
            "include_history": True,
            "detailed": True,
            "time_limit": 5
        }
    }
    
    try:
        response = requests.post(
            f"{base_url}/multi/zero_token/route",
            json=constraint_request,
            timeout=15
        )
        if response.status_code == 200:
            print("  [OK] 制約付きClarify刺激を投入")
        else:
            print(f"  [警告] ステータスコード: {response.status_code}")
    except Exception as e:
        print(f"  [エラー] {e}")
    
    time.sleep(2)
    
    # 刺激③: 回復パターンを1回だけ踏ませる
    print("\n[刺激③] 回復パターンを1回だけ踏ませる")
    print("  回復が必要なリクエストを送信...")
    
    recover_request = {
        "op": "check",
        "intent": "stimulus_recover_pattern",
        "text": "Check the status and recover if needed.",
        "args": {
            "priority": "high",
            "recovery_mode": True,
            "include_history": True
        }
    }
    
    try:
        response = requests.post(
            f"{base_url}/multi/zero_token/route",
            json=recover_request,
            timeout=15
        )
        if response.status_code == 200:
            print("  [OK] 回復パターン刺激を投入")
        else:
            print(f"  [警告] ステータスコード: {response.status_code}")
    except Exception as e:
        print(f"  [エラー] {e}")
    
    print("\n=== [完了] 意図的刺激投入完了 ===")
    print("  3つの刺激を投入しました")
    print("  次のステップ: 追加10〜20件のログ追加を実行")

if __name__ == "__main__":
    inject_stimulus()



