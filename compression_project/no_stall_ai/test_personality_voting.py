"""人格投票の動作確認テストスクリプト（A/B/C）"""
import requests
import time
from typing import Dict, Any

COMMANDER_URL = "http://127.0.0.1:8200"


def send_multi(request_data: Dict[str, Any]) -> Dict[str, Any]:
    resp = requests.post(
        f"{COMMANDER_URL}/multi/zero_token/route",
        json=request_data,
        timeout=20,
    )
    if resp.status_code != 200:
        print(f"[ERROR] status={resp.status_code} body={resp.text[:200]}")
        return {}
    return resp.json()


def show_result(name: str, result: Dict[str, Any]):
    if not result or result.get("status") != "ok":
        print(f"[{name}] invalid response")
        return
    winner = result.get("winner")
    candidates = result.get("candidates", {})
    print(f"\n[{name}] winner: {winner}")
    # sort by final_weight desc
    sorted_items = sorted(
        candidates.items(),
        key=lambda x: x[1].get("final_weight", 0.0),
        reverse=True,
    )
    for cmd, stats in sorted_items:
        print(
            f"  {cmd} ({stats.get('personality','?')}): "
            f"final_weight={stats.get('final_weight',0):.3f}, "
            f"residual={stats.get('residual',0):.3f}, "
            f"success_rate={stats.get('success_rate',0):.3f}, "
            f"elo={stats.get('elo',0):.1f}"
        )


def main():
    cases = [
        (
            "Case1_spike_mini",
            {
                "op": "clarify",
                "intent": "test_spike_mini",
                "args": {"text": "このログを分析して、エラーの原因を特定してください。"},
            },
        ),
        (
            "Case2_bad_pattern",
            {
                "op": "clarify",
                "intent": "test_bad_pattern",
                "args": {"text": "このコードを最適化してください。ただし、パフォーマンスは既に十分です。"},
            },
        ),
        (
            "Case3_exploration",
            {
                "op": "clarify",
                "intent": "test_exploration",
                "args": {"text": "これは何？どうすればいい？"},
            },
        ),
    ]

    results = []
    for name, req in cases:
        print("\n" + "=" * 60)
        print(name)
        print("=" * 60)
        result = send_multi(req)
        show_result(name, result)
        if result:
            results.append((name, result))
        time.sleep(1.5)

    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)
    if not results:
        print("No results")
        return
    winners = {}
    for name, res in results:
        win = res.get("winner", "unknown")
        winners.setdefault(win, []).append(name)
    for win, names in winners.items():
        print(f"  {win}: {len(names)} wins ({', '.join(names)})")


if __name__ == "__main__":
    main()



