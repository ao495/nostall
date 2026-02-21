import os
import json
import glob
import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime
from pathlib import Path


def load_daemon_metrics(
    path: str = "no_stall_ai/daemon_logs/daemon_metrics.json"
) -> dict:
    """
    NoStall Daemon メトリクスを読み込む
    
    Args:
        path: メトリクスファイルのパス（プロジェクトルートからの相対パス）
    
    Returns:
        メトリクスの辞書（読み込み失敗時は空辞書）
    """
    try:
        # プロジェクトルートを取得（dashboard_builder.py から見て ../../）
        script_dir = Path(__file__).parent
        project_root = script_dir.parent.parent
        metrics_path = project_root / path
        
        if not metrics_path.exists():
            print(f"[dashboard_builder] ⚠️ Daemon metrics not found: {metrics_path}")
            return {}
        
        with open(metrics_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        print(f"[dashboard_builder] ⚠️ Failed to parse daemon metrics: {e}")
        return {}
    except Exception as e:
        print(f"[dashboard_builder] ⚠️ Failed to load daemon metrics: {e}")
        return {}


def build_dashboard(
    reports_dir="flux_pro/reports",
    archive_dir="flux_pro/reports/archive",
    output_html="flux_pro/reports/dashboard.html"
):
    """
    📊 Flux Pro + NoStall ダッシュボードを構築し、
       週次レポートをHTMLで可視化・アーカイブ化する。
    """

    os.makedirs(archive_dir, exist_ok=True)

    # ===== 最新CSVを取得 =====
    csv_files = sorted(glob.glob(os.path.join(reports_dir, "summary_plus.csv")))
    if not csv_files:
        print("[dashboard_builder] ❌ No summary_plus.csv found.")
        return

    df = pd.read_csv(csv_files[-1])

    if "compression_ratio" not in df.columns:
        print("[dashboard_builder] ⚠️ Invalid CSV (missing compression_ratio).")
        return

    if "cycle" not in df.columns and "compression_ratio" in df.columns:
        df["cycle"] = range(1, len(df) + 1)
        df["compression_rate"] = df["compression_ratio"]
        df["recovery_rate"] = 0
        df["improvement_score"] = df["compression_ratio"].diff().fillna(0)

    # メトリクス計算
    df["cycle"] = df.get("cycle", range(1, len(df) + 1))
    df["improvement"] = df["compression_ratio"].diff().fillna(0)
    latest = df.iloc[-1]
    max_ratio = df["compression_ratio"].max()
    total_cycles = len(df)
    total_samples = int(df["samples"].sum()) if "samples" in df.columns else total_cycles

    # ===== グラフ作成 =====
    fig, ax = plt.subplots(figsize=(8, 5))
    fig.patch.set_facecolor("#f9f9fb")
    ax.set_facecolor("#ffffff")

    ax.plot(
        df["cycle"],
        df["compression_ratio"],
        marker="o",
        color="#04529C",
        linewidth=2,
        markersize=6,
        label="Compression Ratio",
    )
    ax.fill_between(
        df["cycle"],
        df["compression_ratio"],
        color="#04529C",
        alpha=0.08,
    )
    ax.set_title("Compression Ratio Trend", fontsize=13, color="#1a1a1a", pad=16, fontweight="bold")
    ax.set_xlabel("Cycle")
    ax.set_ylabel("Compression Ratio")
    ax.grid(True, linestyle="--", alpha=0.25)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, loc="lower right")

    # ===== 画像保存 =====
    img_path = os.path.join(reports_dir, "dashboard_trend.png")
    plt.tight_layout()
    plt.savefig(img_path)
    print(f"[dashboard_builder] 📈 Trend image saved → {img_path}")

    # ===== HTML出力 =====
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    latest_ratio = latest["compression_ratio"]
    latest_improvement = latest["improvement"]

    # ===== NoStall Daemon / Mini 状態を読み込む =====
    daemon_metrics = load_daemon_metrics()
    daemon_card_html = ""
    
    if daemon_metrics:
        mini_status = daemon_metrics.get("mini_status", "unknown")
        status_color = {
            "active": "🟢",
            "idle": "🟡",
            "error_detected": "🔴",
            "cycle_complete": "🟢",
            "unavailable": "⚪"
        }.get(mini_status, "⚪")
        
        daemon_uptime_minutes = daemon_metrics.get("uptime_minutes", 0)
        daemon_uptime_hours = daemon_uptime_minutes / 60
        daemon_uptime_display = f"{daemon_uptime_minutes:.1f} 分"
        if daemon_uptime_hours >= 1:
            daemon_uptime_display = f"{daemon_uptime_hours:.1f} 時間 ({daemon_uptime_minutes:.1f} 分)"
        
        mini_uptime_seconds = daemon_metrics.get("mini_uptime", 0)
        mini_uptime_minutes = mini_uptime_seconds / 60
        mini_uptime_display = f"{mini_uptime_seconds} 秒"
        if mini_uptime_minutes >= 1:
            mini_uptime_display = f"{mini_uptime_minutes:.1f} 分 ({mini_uptime_seconds} 秒)"
        
        mini_last_seen = daemon_metrics.get("mini_last_seen", "-")
        if mini_last_seen and mini_last_seen != "-":
            try:
                # ISO形式のタイムスタンプを読みやすい形式に変換
                dt = datetime.fromisoformat(mini_last_seen.replace("Z", "+00:00"))
                mini_last_seen = dt.strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                pass
        
        daemon_card_html = f"""
            <div class="card">
                <h3>🧩 NoStall Daemon / Mini 状態</h3>
                <p class="metric"><b>Daemon 稼働時間:</b> <strong>{daemon_uptime_display}</strong></p>
                <p class="metric"><b>再起動回数:</b> <strong>{daemon_metrics.get("auto_restarts", 0)}</strong></p>
                <p class="metric"><b>異常検出:</b> <strong>{daemon_metrics.get("anomalies_detected", 0)}</strong></p>
                <p class="metric"><b>監視回数:</b> <strong>{daemon_metrics.get("total_checks", 0)}</strong></p>
                <hr>
                <p class="metric"><b>Mini 状態:</b> <strong>{status_color} {mini_status}</strong></p>
                <p class="metric"><b>Mini 稼働時間:</b> <strong>{mini_uptime_display}</strong></p>
                <p class="metric"><b>最終応答:</b> <strong>{mini_last_seen}</strong></p>
            </div>
"""

    html_content = f"""
    <html>
    <head>
        <meta charset="utf-8">
        <title>Flux Pro × NoStall — Performance Dashboard</title>
        <style>
            body {{
                font-family: 'Segoe UI', sans-serif;
                background: linear-gradient(180deg, #ffffff 0%, #f6f7fb 100%);
                color: #2d2d2d;
                margin: 0;
                padding: 0;
            }}
            .container {{
                width: 85%;
                max-width: 960px;
                margin: 3em auto 4em;
                text-align: center;
            }}
            h1 {{
                color: #04529C;
                font-size: 2rem;
                margin-bottom: 0.4em;
            }}
            .meta {{
                color: #4f5d75;
                margin-bottom: 1.5em;
            }}
            .graph-frame {{
                background: #ffffff;
                border-radius: 16px;
                box-shadow: 0 12px 28px rgba(15, 23, 42, 0.12);
                padding: 1.2em 1.5em 1.8em;
            }}
            .graph-frame img {{
                width: 100%;
                border-radius: 12px;
                box-shadow: none;
            }}
            .summary {{
                margin-top: 2em;
                background: #ffffff;
                border-radius: 18px;
                padding: 1.6em;
                box-shadow: 0 18px 32px rgba(15, 23, 42, 0.08);
                text-align: left;
            }}
            .summary h2 {{
                margin-top: 0;
                color: #04529C;
            }}
            .summary .metric {{
                margin: 0.4em 0;
                font-size: 1rem;
            }}
            .summary .metric strong {{
                color: #0b7285;
            }}
            .card {{
                margin-top: 2em;
                background: #ffffff;
                border-radius: 18px;
                padding: 1.6em;
                box-shadow: 0 18px 32px rgba(15, 23, 42, 0.08);
                text-align: left;
            }}
            .card h3 {{
                margin-top: 0;
                color: #04529C;
            }}
            .card .metric {{
                margin: 0.4em 0;
                font-size: 1rem;
            }}
            .card .metric strong {{
                color: #0b7285;
            }}
            .card hr {{
                border: none;
                border-top: 1px solid #e5e7eb;
                margin: 1em 0;
            }}
            footer {{
                margin-top: 2em;
                font-size: 0.85rem;
                color: #7a8599;
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Flux Pro × NoStall — Performance Dashboard</h1>
            <p class="meta">📅 Last updated: {timestamp} &nbsp;•&nbsp; 🔁 Total cycles: {total_cycles}</p>

            <div class="graph-frame">
                <img src="dashboard_trend.png" alt="Trend Graph">
            </div>

            <div class="summary">
                <h2>Summary</h2>
                <p class="metric">Total Cycles: <strong>{total_cycles}</strong></p>
                <p class="metric">Latest Compression Ratio: <strong>{latest_ratio:.2f}</strong></p>
                <p class="metric">Latest Improvement: <strong>{latest_improvement:.3f}</strong></p>
                <p class="metric">Max Compression Ratio: <strong>{max_ratio:.2f}</strong></p>
                <p class="metric">Total Samples: <strong>{total_samples}</strong></p>
            </div>
{daemon_card_html}
        </div>
        <footer>Flux Pro Analytics • Empowered by NoStall PDCA</footer>
        
        <!-- 自動リロードスクリプト（5分ごと） -->
        <script>
            // ページ読み込み時にフェードイン
            document.body.style.opacity = 0;
            window.addEventListener('load', function() {{
                document.body.style.transition = 'opacity 0.3s';
                document.body.style.opacity = 1;
            }});
            
            // 5分ごとに自動リロード（300000 ms = 5分）
            setTimeout(function() {{
                // リロード前にフェードアウト
                document.body.style.transition = 'opacity 0.5s';
                document.body.style.opacity = 0.5;
                
                setTimeout(function() {{
                    window.location.reload();
                }}, 500);
            }}, 300000);
            
            // リロードまでの残り時間を表示（オプション）
            var countdown = 300; // 5分 = 300秒
            var countdownElement = document.createElement('div');
            countdownElement.style.cssText = 'position: fixed; bottom: 20px; right: 20px; background: rgba(0,0,0,0.7); color: white; padding: 10px 15px; border-radius: 8px; font-size: 12px; z-index: 1000;';
            countdownElement.innerHTML = '🔄 Auto-refresh in <span id="countdown">5:00</span>';
            document.body.appendChild(countdownElement);
            
            var countdownInterval = setInterval(function() {{
                countdown--;
                var minutes = Math.floor(countdown / 60);
                var seconds = countdown % 60;
                document.getElementById('countdown').textContent = minutes + ':' + (seconds < 10 ? '0' : '') + seconds;
                
                if (countdown <= 0) {{
                    clearInterval(countdownInterval);
                }}
            }}, 1000);
        </script>
    </body>
    </html>
    """

    with open(output_html, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"[dashboard_builder] ✅ Dashboard built → {output_html}")
    print(f"[dashboard_builder] 🔄 Auto-refresh enabled (5 minutes)")
if __name__ == "__main__":
    build_dashboard()
