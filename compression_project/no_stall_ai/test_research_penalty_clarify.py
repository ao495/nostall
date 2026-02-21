"""
研究者Commanderのペナルティ発火テスト（ClarifyMini/PatternDetectMini使用）
"""
import requests
import json
import time

COMMANDER_URL = "http://127.0.0.1:8200"

def test_research_penalty_with_problematic_minis():
    """研究者CommanderがClarifyMini/PatternDetectMiniに対してペナルティを適用するかテスト"""
    
    # ClarifyMiniやPatternDetectMiniを使うタスク
    test_cases = [
        {
            "name": "ClarifyMini使用テスト（異常ログに記録されているMini）",
            "request": {
                "op": "clarify",
                "intent": "clarify_ambiguous_text",
                "args": {
                    "text": "この文章のあいまいさを修正して、明確にしてください。"
                }
            },
            "expected_mini": "ClarifyMini"
        },
        {
            "name": "PatternDetectMini使用テスト（異常ログに記録されているMini）",
            "request": {
                "op": "check",
                "intent": "pattern_detect",
                "args": {
                    "text": "この文章中のパターンを分類して、構造を分析してください。"
                }
            },
            "expected_mini": "PatternDetectMini"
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
                personality_weight = stats.get("personality_weight", 0.0)
                
                # 研究者Commanderの詳細を表示
                if personality == "research":
                    print(f"  {cmd} ({personality}): final_weight={final_weight:.3f}, "
                          f"personality_weight={personality_weight:.3f}, "
                          f"residual={residual:.3f}, elo={elo:.1f} [RESEARCH]")
                else:
                    print(f"  {cmd} ({personality}): final_weight={final_weight:.3f}, "
                          f"personality_weight={personality_weight:.3f}, "
                          f"residual={residual:.3f}, elo={elo:.1f}")
            
            # 研究者Commanderのペナルティが適用されているか確認
            research_candidate = candidates.get("C", {})
            if research_candidate:
                research_weight = research_candidate.get("personality_weight", 0.0)
                other_weights = [v.get("personality_weight", 0.0) for k, v in candidates.items() if k != "C"]
                if other_weights:
                    avg_other_weight = sum(other_weights) / len(other_weights)
                    if research_weight < avg_other_weight * 0.8:
                        print(f"\n[SUCCESS] Research Commander applied penalty!")
                        print(f"   Research weight: {research_weight:.3f}")
                        print(f"   Average other weight: {avg_other_weight:.3f}")
                    else:
                        print(f"\n[WARNING] Research Commander penalty may not be applied")
                        print(f"   Research weight: {research_weight:.3f}")
                        print(f"   Average other weight: {avg_other_weight:.3f}")
        
        except Exception as e:
            print(f"[ERROR] {e}")
            import traceback
            traceback.print_exc()
        
        time.sleep(1)

if __name__ == "__main__":
    test_research_penalty_with_problematic_minis()

