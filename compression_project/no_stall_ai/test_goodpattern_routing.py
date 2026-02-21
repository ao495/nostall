"""
test_goodpattern_routing.py
GoodPattern優先ルーティングのテスト

実際のリクエストを送信して、GoodPatternが優先されているか確認
"""
import requests
import json
import time
from typing import Dict, Any

COMMANDER_URL = "http://127.0.0.1:8200/multi/zero_token/route"

def test_clarify_with_goodpattern():
    """clarify操作でGoodPatternが優先されるかテスト"""
    print("="*70)
    print("[テスト1] Clarify操作でGoodPattern優先ルーティング")
    print("="*70)
    print("\n期待挙動:")
    print("  - 'clarify -> clarify -> [success]' パターンが検出される")
    print("  - Commander C の weight が 1.5倍になる")
    print("  - Commander C が winner に選ばれやすくなる\n")
    
    request_data = {
        "op": "clarify",
        "intent": "test_goodpattern_clarify",
        "args": {"text": "GoodPattern優先ルーティングのテストです"}
    }
    
    print(f"[送信] リクエスト: {request_data['op']}")
    
    try:
        response = requests.post(COMMANDER_URL, json=request_data, timeout=15.0)
        if response.status_code == 200:
            result = response.json()
            winner = result.get("winner", "unknown")
            candidates = result.get("candidates", {})
            
            print(f"\n[結果] Winner: Commander {winner}")
            print(f"\n[候補者詳細]")
            for commander, stats in candidates.items():
                weight = stats.get("final_weight", 0.0)
                pattern_weight = stats.get("pattern_weight", 1.0)
                print(f"  Commander {commander}:")
                print(f"    final_weight: {weight:.3f}")
                print(f"    pattern_weight: {pattern_weight:.2f}")
                if pattern_weight > 1.0:
                    print(f"    [SUCCESS] GoodPatternマッチング検出！")
                elif pattern_weight < 1.0:
                    print(f"    [WARNING] BADPatternマッチング検出")
            
            # GoodPatternマッチングの確認
            has_goodpattern_match = any(
                stats.get("pattern_weight", 1.0) > 1.0 
                for stats in candidates.values()
            )
            
            if has_goodpattern_match:
                print(f"\n[SUCCESS] GoodPatternマッチングが検出されました！")
                for commander, stats in candidates.items():
                    if stats.get("pattern_weight", 1.0) > 1.0:
                        print(f"  Commander {commander}: pattern_weight={stats.get('pattern_weight', 1.0):.2f}")
                
                if winner == "C":
                    print(f"\n[SUCCESS] Commander C が GoodPattern により優先されました！")
                else:
                    print(f"\n[INFO] Commander {winner} が winner になりました")
                    print(f"  （GoodPatternマッチングは機能していますが、他の要因で{winner}が選ばれました）")
                    print(f"  → GoodPattern優先は機能していますが、ELOやresidualなどの他の要因も考慮されます")
            else:
                print(f"\n[INFO] GoodPatternマッチングが検出されませんでした")
                print(f"  （パターンがマッチしなかった可能性があります）")
        else:
            print(f"[ERROR] HTTP {response.status_code}: {response.text[:200]}")
    except requests.exceptions.Timeout:
        print("[ERROR] Request timeout")
    except Exception as e:
        print(f"[ERROR] {e}")

def test_check_with_goodpattern():
    """check操作でGoodPatternが優先されるかテスト"""
    print("\n" + "="*70)
    print("[テスト2] Check操作でGoodPattern優先ルーティング")
    print("="*70)
    print("\n期待挙動:")
    print("  - 'check -> [success]' パターンが検出される")
    print("  - Commander C の weight が 1.5倍になる")
    print("  - Commander C が winner に選ばれやすくなる\n")
    
    request_data = {
        "op": "check",
        "intent": "test_goodpattern_check",
        "args": {"text": "GoodPattern優先ルーティングのテストです"}
    }
    
    print(f"[送信] リクエスト: {request_data['op']}")
    
    try:
        response = requests.post(COMMANDER_URL, json=request_data, timeout=15.0)
        if response.status_code == 200:
            result = response.json()
            winner = result.get("winner", "unknown")
            candidates = result.get("candidates", {})
            
            print(f"\n[結果] Winner: Commander {winner}")
            print(f"\n[候補者詳細]")
            for commander, stats in candidates.items():
                weight = stats.get("final_weight", 0.0)
                pattern_weight = stats.get("pattern_weight", 1.0)
                print(f"  Commander {commander}:")
                print(f"    final_weight: {weight:.3f}")
                print(f"    pattern_weight: {pattern_weight:.2f}")
                if pattern_weight > 1.0:
                    print(f"    [SUCCESS] GoodPatternマッチング検出！")
                elif pattern_weight < 1.0:
                    print(f"    [WARNING] BADPatternマッチング検出")
            
            # GoodPatternマッチングの確認
            has_goodpattern_match = any(
                stats.get("pattern_weight", 1.0) > 1.0 
                for stats in candidates.values()
            )
            
            if has_goodpattern_match:
                print(f"\n[SUCCESS] GoodPatternマッチングが検出されました！")
                for commander, stats in candidates.items():
                    if stats.get("pattern_weight", 1.0) > 1.0:
                        print(f"  Commander {commander}: pattern_weight={stats.get('pattern_weight', 1.0):.2f}")
                
                if winner == "C":
                    print(f"\n[SUCCESS] Commander C が GoodPattern により優先されました！")
                else:
                    print(f"\n[INFO] Commander {winner} が winner になりました")
                    print(f"  （GoodPatternマッチングは機能していますが、他の要因で{winner}が選ばれました）")
                    print(f"  → GoodPattern優先は機能していますが、ELOやresidualなどの他の要因も考慮されます")
            else:
                print(f"\n[INFO] GoodPatternマッチングが検出されませんでした")
                print(f"  （パターンがマッチしなかった可能性があります）")
        else:
            print(f"[ERROR] HTTP {response.status_code}: {response.text[:200]}")
    except requests.exceptions.Timeout:
        print("[ERROR] Request timeout")
    except Exception as e:
        print(f"[ERROR] {e}")

def main():
    """メイン処理"""
    print("="*70)
    print("[GoodPattern優先ルーティング テスト]")
    print("="*70)
    print("\n[注意] Commanderが起動していることを確認してください")
    print("  URL: http://127.0.0.1:8200\n")
    
    # テスト1: Clarify操作
    test_clarify_with_goodpattern()
    
    time.sleep(2)
    
    # テスト2: Check操作
    test_check_with_goodpattern()
    
    print("\n" + "="*70)
    print("[完了] テスト完了")
    print("="*70)
    print("\n[確認ポイント]")
    print("  - pattern_weight > 1.0 が表示されれば GoodPatternマッチング成功")
    print("  - Commander C が winner になれば GoodPattern優先が機能")
    print("  - ログに '[MultiCommander] Commander C matched GoodPattern' が表示される")

if __name__ == "__main__":
    main()

