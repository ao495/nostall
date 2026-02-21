"""
研究者Commanderのペナルティ発火テスト（ClarifyMini/PatternDetectMiniを強制的に使用）
"""
import requests
import json
import time

COMMANDER_URL = "http://127.0.0.1:8200"

def test_research_penalty_force_clarify():
    """研究者CommanderがClarifyMini/PatternDetectMiniに対してペナルティを適用するかテスト"""
    
    # ClarifyMiniやPatternDetectMiniを確実に呼ぶタスク
    test_cases = [
        {
            "name": "ClarifyMini強制使用テスト（文章校正タスク）",
            "request": {
                "op": "clarify",
                "intent": "clarify_ambiguous_text",
                "args": {
                    "text": "次の文章は誤解を招きやすく曖昧です。意味が明確になるよう大幅に書き換えてください。\n\n文章：「サービスの提供状況については必要に応じて対応を見直す場合があります。」"
                }
            },
            "expected_mini": "ClarifyMini"
        },
        {
            "name": "PatternDetectMini強制使用テスト（パターン分類タスク）",
            "request": {
                "op": "check",
                "intent": "pattern_detect",
                "args": {
                    "text": "以下の文章から出現するパターンを抽出して分類してください。\n\nパターン分類作業です。この文章には複数のパターンが含まれています。"
                }
            },
            "expected_mini": "PatternDetectMini"
        },
        {
            "name": "ClarifyMini明示指定テスト（op=clarify）",
            "request": {
                "op": "clarify",
                "intent": "clarify",
                "args": {
                    "text": "この文章を明確にして、曖昧な表現を修正してください。"
                }
            },
            "expected_mini": "ClarifyMini"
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
            route = data.get("route", {})
            
            print(f"\nWinner: {winner}")
            print(f"Route target_mini: {route.get('target_mini')}")
            print(f"Route action: {route.get('action')}")
            print("\nCandidates:")
            
            for cmd, stats in sorted(
                candidates.items(),
                key=lambda x: x[1].get("final_weight", 0.0),
                reverse=True
            ):
                personality = stats.get("personality", "?")
                final_weight = stats.get("final_weight", 0.0)
                personality_weight = stats.get("personality_weight", 0.0)
                residual = stats.get("residual", 0.0)
                elo = stats.get("elo", 0.0)
                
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
                        print(f"   Penalty ratio: {research_weight / avg_other_weight:.2%}")
                    else:
                        print(f"\n[WARNING] Research Commander penalty may not be applied")
                        print(f"   Research weight: {research_weight:.3f}")
                        print(f"   Average other weight: {avg_other_weight:.3f}")
                        print(f"   Penalty ratio: {research_weight / avg_other_weight:.2%}")
            
            # target_miniが期待通りか確認
            target_mini = route.get("target_mini")
            if target_mini:
                expected = case["expected_mini"].replace("Mini", "").lower()
                if target_mini.lower() == expected or target_mini.lower() == case["expected_mini"].lower():
                    print(f"\n[SUCCESS] Expected mini ({case['expected_mini']}) was selected!")
                else:
                    print(f"\n[INFO] Selected mini: {target_mini} (expected: {case['expected_mini']})")
        
        except Exception as e:
            print(f"[ERROR] {e}")
            import traceback
            traceback.print_exc()
        
        time.sleep(1)

if __name__ == "__main__":
    test_research_penalty_force_clarify()



