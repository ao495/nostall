"""
研究者Commanderのペナルティ発火テスト
"""
import requests
import json

COMMANDER_URL = "http://127.0.0.1:8200"

def test_research_penalty():
    """研究者Commanderがペナルティを適用するかテスト"""
    
    # ClarifyMiniが含まれるタスク（異常ログに記録されている）
    test_cases = [
        {
            "name": "ClarifyMini異常テスト",
            "request": {
                "op": "clarify",
                "intent": "test_clarify_anomaly",
                "args": {
                    "text": "これは完全に壊れたテキスト :::: ??? 何を求めている？"
                }
            }
        },
        {
            "name": "PatternDetectMini異常テスト",
            "request": {
                "op": "check",
                "intent": "test_pattern_anomaly",
                "args": {
                    "text": "このコードを最適化してください。ただし、パフォーマンスは既に十分です。"
                }
            }
        }
    ]
    
    for case in test_cases:
        print(f"\n{'='*60}")
        print(case["name"])
        print('='*60)
        
        try:
            resp = requests.post(
                f"{COMMANDER_URL}/multi/zero_token/route",
                json=case["request"],
                timeout=15
            )
            
            if resp.status_code != 200:
                print(f"[ERROR] status={resp.status_code}, body={resp.text[:200]}")
                continue
            
            data = resp.json()
            winner = data.get("winner")
            candidates = data.get("candidates", {})
            
            print(f"\nWinner: {winner}")
            print("\nCandidates:")
            
            for cmd, stats in sorted(
                candidates.items(),
                key=lambda x: x[1].get("final_weight", 0.0),
                reverse=True
            ):
                personality = stats.get("personality", "?")
                final_weight = stats.get("final_weight", 0.0)
                residual = stats.get("residual", 0.0)
                elo = stats.get("elo", 0.0)
                
                # 研究者Commanderの詳細を表示
                if personality == "research":
                    print(f"  {cmd} ({personality}): final_weight={final_weight:.3f}, residual={residual:.3f}, elo={elo:.1f} [RESEARCH]")
                else:
                    print(f"  {cmd} ({personality}): final_weight={final_weight:.3f}, residual={residual:.3f}, elo={elo:.1f}")
        
        except Exception as e:
            print(f"[ERROR] {e}")

if __name__ == "__main__":
    test_research_penalty()



