# no_stall_ai/no_stall/dashboard/cli_dashboard.py
"""
CLI ダッシュボード - ターミナルでざっと状況確認できる簡易ビュー
"""
from __future__ import annotations

import argparse
from .data_loader import build_dashboard_metrics


def run_cli_dashboard() -> None:
    """CLIダッシュボードを実行"""
    metrics = build_dashboard_metrics()
    data = metrics.as_dict()

    print("=" * 60)
    print("🚀 NoStall Cluster Dashboard (CLI)")
    print("=" * 60)
    print(f"Generated at : {data['generated_at']}")
    
    ch = data["cluster_health"]
    status_emoji = {
        "ok": "✅",
        "warning": "⚠️",
        "error": "❌"
    }.get(ch['status'], "❓")
    
    print(f"Cluster      : {status_emoji} {ch['status']} (last selftest: {ch['last_selftest'] or 'N/A'})")
    print()
    
    print("📊 Pipeline Summary")
    print("-" * 60)
    print(f"Total requests : {data['total_requests']}")
    print(f"Success rate   : {data['success_rate'] * 100:.1f}%")
    print(f"Avg latency    : {data['avg_latency_ms']:.2f} ms")
    print(
        "Avg drift      : "
        + (
            "N/A"
            if data["avg_drift_score"] is None
            else f"{data['avg_drift_score']:.3f}"
        )
    )
    
    if ch.get("last_warnings"):
        print("\n⚠️  Warnings:")
        for w in ch["last_warnings"][:5]:
            print(f"  - {w}")
    
    if ch.get("last_errors"):
        print("\n❌ Errors:")
        for e in ch["last_errors"][:5]:
            print(f"  - {e}")
    
    print("\n📋 Roles Usage")
    print("-" * 60)
    for r, c in sorted(data["roles"].items(), key=lambda x: x[0]):
        print(f"  {r:15s}: {c:5d} calls")

    print("\n🔍 Clarify by Depth")
    print("-" * 60)
    for depth in sorted(data["clarify_by_depth"].keys(), key=lambda x: int(x) if x.isdigit() else 999):
        s = data["clarify_by_depth"][depth]
        print(
            f"  Depth {depth:2s}: calls={s['calls']:5d}, "
            f"avg_latency={s['avg_latency_ms']:7.2f} ms, "
            f"avg_drift={s['avg_drift'] if s['avg_drift'] is not None else 'N/A':>6s}"
        )

    print("\n🏆 Top Minis by Calls")
    print("-" * 60)
    minis = list(data["mini_stats"].items())
    minis.sort(key=lambda kv: kv[1]["calls"], reverse=True)
    for mid, s in minis[:10]:
        error_indicator = "❌" if s["errors"] > 0 else "✅"
        print(
            f"  {error_indicator} {mid:30s}: calls={s['calls']:5d}, "
            f"errors={s['errors']:3d}, "
            f"avg_latency={s['avg_latency_ms']:7.2f} ms"
        )
        if s["last_used"]:
            print(f"      Last used: {s['last_used']}")
    
    print("\n" + "=" * 60)


def main() -> None:
    """メイン関数"""
    parser = argparse.ArgumentParser(description="NoStall Dashboard CLI")
    _ = parser.parse_args()
    run_cli_dashboard()


if __name__ == "__main__":
    main()














