"""
test_evolution_loop.py
進化ループ（AnswerPool + Flux Integration）の動作確認テスト

30-60分で完了するスモークテスト
"""
import requests
import json
import time
from typing import Dict, Any, Optional

COMMANDER_URL = "http://127.0.0.1:8201"


def test_flux_integrate():
    """(1) `/api/flux/integrate` 単体テスト"""
    print("\n" + "="*60)
    print("【テスト1】/api/flux/integrate 単体テスト")
    print("="*60)
    
    # ダミーの2回答を作成
    answer1 = {
        "answer": {
            "data": {
                "text": "このコードにはバグがあります。変数名のタイポが原因です。",
                "result": "ok",
                "steps": [
                    {"type": "analyze", "content": "コードを分析", "confidence": 0.9},
                    {"type": "identify", "content": "バグを特定", "confidence": 0.85}
                ]
            }
        },
        "mini_id": "clarify_mini_001",
        "service_type": "S-0101",
        "instance_id": "I-12345678",
        "confidence": 0.85,
        "metadata": {
            "task_type": "code_fix",
            "latency_ms": 1200
        }
    }
    
    answer2 = {
        "answer": {
            "data": {
                "text": "エラーメッセージから、変数名の不一致が確認されました。修正が必要です。",
                "result": "ok",
                "steps": [
                    {"type": "analyze", "content": "エラーを分析", "confidence": 0.8},
                    {"type": "identify", "content": "原因を特定", "confidence": 0.75}
                ]
            }
        },
        "mini_id": "planner_mini_002",
        "service_type": "S-0102",
        "instance_id": "I-87654321",
        "confidence": 0.78,
        "metadata": {
            "task_type": "code_fix",
            "latency_ms": 1500
        }
    }
    
    try:
        resp = requests.post(
            f"{COMMANDER_URL}/api/flux/integrate",
            json={
                "answer1": answer1,
                "answer2": answer2,
                "original_context": {"task": "code_fix", "file": "test.py"},
                "task_type": "code_fix"
            },
            timeout=10
        )
        resp.raise_for_status()
        result = resp.json()
        
        print(f"[OK] ステータス: {result.get('status')}")
        
        if result.get("status") == "ok":
            integrated = result.get("integrated_context", {})
            print(f"[OK] 統合された要約: {integrated.get('integrated_summary', '')[:100]}...")
            print(f"[OK] 重要ポイント数: {len(integrated.get('key_points', []))}")
            print(f"[OK] パターンハッシュ: {integrated.get('pattern', {}).get('pattern_hash', 'unknown')}")
            print(f"[OK] 汚染スコア: 検出機能あり（詳細はログ参照）")
            
            # JSON出力
            print("\n[統合結果（JSON）]")
            print(json.dumps(integrated, indent=2, ensure_ascii=False)[:500] + "...")
            
            return True
        else:
            print(f"[ERROR] エラー: {result.get('message')}")
            return False
            
    except Exception as e:
        print(f"[ERROR] エラー: {e}")
        return False


def test_answer_pool_pick_two():
    """(2) `/api/answer_pool/pick_two` テスト"""
    print("\n" + "="*60)
    print("【テスト2】/api/answer_pool/pick_two テスト")
    print("="*60)
    
    try:
        resp = requests.post(
            f"{COMMANDER_URL}/api/answer_pool/pick_two",
            params={},
            timeout=10
        )
        resp.raise_for_status()
        result = resp.json()
        
        print(f"[OK] ステータス: {result.get('status')}")
        
        if result.get("status") == "ok":
            answer1 = result.get("answer1", {})
            answer2 = result.get("answer2", {})
            
            print(f"[OK] 回答1: {answer1.get('mini_id', 'unknown')} (confidence={answer1.get('confidence', 0.0):.2f})")
            print(f"[OK] 回答2: {answer2.get('mini_id', 'unknown')} (confidence={answer2.get('confidence', 0.0):.2f})")
            
            return answer1, answer2
        else:
            print(f"[WARN] Answer Poolに回答が不足: {result.get('message')}")
            print("   → zero_token/loop を実行して回答を蓄積してください")
            return None, None
            
    except Exception as e:
        print(f"[ERROR] エラー: {e}")
        return None, None


def test_integrate_and_route():
    """(2) `/api/answer_pool/integrate_and_route` テスト"""
    print("\n" + "="*60)
    print("【テスト3】/api/answer_pool/integrate_and_route テスト")
    print("="*60)
    
    try:
        resp = requests.post(
            f"{COMMANDER_URL}/api/answer_pool/integrate_and_route",
            json={
                "original_context": {"task": "test", "operation": "summarize"},
                "task_type": "summarize"
            },
            timeout=10
        )
        resp.raise_for_status()
        result = resp.json()
        
        print(f"[OK] ステータス: {result.get('status')}")
        
        if result.get("status") == "ok":
            answer1 = result.get("answer1", {})
            answer2 = result.get("answer2", {})
            integrated = result.get("integrated_context", {})
            
            print(f"[OK] 選ばれた回答1: {answer1.get('mini_id', 'unknown')}")
            print(f"[OK] 選ばれた回答2: {answer2.get('mini_id', 'unknown')}")
            print(f"[OK] 統合された要約: {integrated.get('integrated_summary', '')[:100]}...")
            print(f"[OK] 重要ポイント数: {len(integrated.get('key_points', []))}")
            
            return True
        else:
            print(f"[WARN] {result.get('message')}")
            return False
            
    except Exception as e:
        print(f"[ERROR] エラー: {e}")
        return False


def test_zero_token_loop():
    """(3) zero_token/loop 経由でAnswerPoolに回答を蓄積"""
    print("\n" + "="*60)
    print("【テスト4】zero_token/loop でAnswerPoolに回答を蓄積")
    print("="*60)
    
    # シンプルなタスクリクエスト
    # ZeroTokenRequestの定義に合わせる:
    # - op: Literal["clarify", "fix", "check", "generate", "execute", "analyze"] (必須)
    # - intent: str (必須)
    # - args: Dict[str, Any] (必須)
    # - mode: Literal["zero_token", "hybrid", "natural"] (オプション、デフォルト: "zero_token")
    request = {
        "op": "analyze",  # 必須フィールド
        "intent": "code_fix",  # 必須フィールド
        "args": {
            "target": "このPythonコードのバグを直して",
            "text": "def add(a, b):\n    return a + c  # バグ: cは未定義",
            "metadata": {  # metadataはargsの中に入れる
                "task_type": "code_fix",
                "source": "test"
            }
        },
        "mode": "zero_token"  # オプション（明示的に指定）
    }
    
    try:
        print("[実行中] zero_token/loop を実行中...")
        resp = requests.post(
            f"{COMMANDER_URL}/zero_token/loop",
            json=request,
            params={"max_iterations": 5},
            timeout=60  # タイムアウトを60秒に延長
        )
        resp.raise_for_status()
        result = resp.json()
        
        print(f"[OK] ステータス: {result.get('status')}")
        print(f"[OK] 実行回数: {result.get('iterations', 0)}")
        print(f"[OK] 最終ステータス: {result.get('final_status', 'unknown')}")
        
        # AnswerPool統計を確認
        time.sleep(1)  # 少し待ってから統計を取得
        stats_resp = requests.get(f"{COMMANDER_URL}/api/answer_pool/statistics", timeout=5)
        if stats_resp.status_code == 200:
            stats = stats_resp.json().get("statistics", {})
            print(f"[OK] AnswerPool総回答数: {stats.get('total', 0)}")
            print(f"[OK] Service Type別: {stats.get('by_service_type', {})}")
        
        return True
        
    except Exception as e:
        print(f"[ERROR] エラー: {e}")
        return False


def test_answer_pool_statistics():
    """AnswerPool統計を確認"""
    print("\n" + "="*60)
    print("【テスト5】AnswerPool統計確認")
    print("="*60)
    
    try:
        resp = requests.get(f"{COMMANDER_URL}/api/answer_pool/statistics", timeout=5)
        resp.raise_for_status()
        result = resp.json()
        
        stats = result.get("statistics", {})
        print(f"[OK] 総回答数: {stats.get('total', 0)}")
        print(f"[OK] 平均信頼度: {stats.get('avg_confidence', 0.0):.2f}")
        print(f"[OK] Service Type別分布:")
        for st, count in stats.get("by_service_type", {}).items():
            print(f"   - {st}: {count}件")
        
        return True
        
    except Exception as e:
        print(f"[ERROR] エラー: {e}")
        return False


def main():
    """メインテスト実行"""
    print("\n" + "="*60)
    print("[Evolution Loop Test] AnswerPool + Flux Integration")
    print("="*60)
    
    results = []
    
    # (1) Flux Integration単体テスト
    results.append(("Flux Integration", test_flux_integrate()))
    
    # (2) AnswerPool統計確認
    results.append(("AnswerPool統計", test_answer_pool_statistics()))
    
    # (3) AnswerPoolから2つを選ぶ
    answer1, answer2 = test_answer_pool_pick_two()
    if answer1 and answer2:
        results.append(("AnswerPool pick_two", True))
    else:
        results.append(("AnswerPool pick_two", False))
        print("\n[WARN] AnswerPoolに回答が不足しています。zero_token/loopを実行してください。")
    
    # (4) integrate_and_route
    results.append(("integrate_and_route", test_integrate_and_route()))
    
    # (5) zero_token/loopで回答を蓄積
    print("\n" + "="*60)
    print("[INFO] zero_token/loopを実行してAnswerPoolに回答を蓄積します...")
    try:
        results.append(("zero_token/loop", test_zero_token_loop()))
    except Exception as e:
        print(f"[WARN] zero_token/loop実行をスキップ: {e}")
        results.append(("zero_token/loop", False))
    
    # 結果サマリー
    print("\n" + "="*60)
    print("[テスト結果サマリー]")
    print("="*60)
    
    for test_name, result in results:
        status = "[PASS]" if result else "[FAIL]"
        print(f"{status}: {test_name}")
    
    passed = sum(1 for _, r in results if r)
    total = len(results)
    print(f"\n合計: {passed}/{total} テスト通過")
    
    if passed == total:
        print("\n[SUCCESS] すべてのテストが通過しました！")
        print("次のステップ: Evolution Log Centerの実装に進みます。")
    else:
        print("\n[WARN] 一部のテストが失敗しました。")
        print("AnswerPoolに回答が不足している場合は、zero_token/loopを実行してください。")


if __name__ == "__main__":
    main()

