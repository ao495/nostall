"""
swarm_log_viewer_gui.py
アリ構造ログビューアーGUI

Streamlitベースのアリ構造ログ可視化GUI
"""

import streamlit as st
import requests
import json
from pathlib import Path
from datetime import datetime
import sys

# パスを追加
sys.path.insert(0, str(Path(__file__).parent))

from no_stall_ai.no_stall.mini_services.swarm_log_viewer import SwarmLogViewer

# ページ設定
st.set_page_config(
    page_title="アリ構造ログビューアー",
    page_icon="🐜",
    layout="wide",
    initial_sidebar_state="expanded"
)

# カスタムCSS
st.markdown("""
<style>
    .role-worker { background-color: #e3f2fd; padding: 1rem; border-radius: 0.5rem; margin: 0.5rem 0; }
    .role-builder { background-color: #f3e5f5; padding: 1rem; border-radius: 0.5rem; margin: 0.5rem 0; }
    .role-scout { background-color: #fff3e0; padding: 1rem; border-radius: 0.5rem; margin: 0.5rem 0; }
    .role-queen { background-color: #fff9c4; padding: 1rem; border-radius: 0.5rem; margin: 0.5rem 0; }
    .role-optimizer { background-color: #e8f5e9; padding: 1rem; border-radius: 0.5rem; margin: 0.5rem 0; }
    .health-good { color: #28a745; font-weight: bold; }
    .health-warning { color: #ffc107; font-weight: bold; }
    .health-bad { color: #dc3545; font-weight: bold; }
</style>
""", unsafe_allow_html=True)

# タイトル
st.title("🐜 アリ構造ログビューアー")
st.markdown("アリ構造（Mini大量運用）のログを分かりやすくまとめて表示")

# サイドバー
with st.sidebar:
    st.header("⚙️ 設定")
    
    auto_refresh = st.checkbox("自動更新", value=True)
    refresh_interval = st.slider("更新間隔（秒）", min_value=1, max_value=30, value=5)
    
    if st.button("🔄 更新", use_container_width=True):
        st.rerun()
    
    st.markdown("---")
    st.header("📊 フィルター")
    
    show_worker = st.checkbox("👷 Worker (Clarify)", value=True)
    show_builder = st.checkbox("🏗️ Builder (Commit)", value=True)
    show_scout = st.checkbox("🔍 Scout (Inspector)", value=True)
    show_queen = st.checkbox("👑 Queen (Reviewer)", value=True)
    show_optimizer = st.checkbox("⚡ Optimizer", value=True)
    show_other = st.checkbox("❓ Other", value=True)

# ログビューアーを初期化
viewer = SwarmLogViewer()

# アリ構造ステータスを取得
try:
    status = viewer.get_swarm_status()
except Exception as e:
    st.error(f"❌ ステータス取得に失敗しました: {e}")
    st.stop()

# 全体統計
st.markdown("---")
st.subheader("📊 全体統計")

col1, col2, col3, col4 = st.columns(4)
with col1:
    st.metric("総Mini数", status["total_minis"])
with col2:
    stats = status["statistics"]
    st.metric("平均レイテンシ", f"{stats['avg_latency']:.2f}ms")
with col3:
    st.metric("平均稼働時間", f"{stats['avg_uptime']:.2f}時間")
with col4:
    by_status = stats["by_status"]
    active_count = by_status.get("active", 0)
    st.metric("アクティブ", active_count)

# ステータス別統計
st.markdown("### ステータス別")
status_cols = st.columns(len(by_status))
for i, (status_name, count) in enumerate(by_status.items()):
    with status_cols[i]:
        if status_name == "active":
            st.success(f"✅ {status_name}: {count}")
        elif status_name == "idle":
            st.warning(f"⚠️ {status_name}: {count}")
        elif status_name == "stale":
            st.error(f"❌ {status_name}: {count}")
        else:
            st.info(f"ℹ️ {status_name}: {count}")

st.markdown("---")

# 役割別ステータス
st.subheader("🐜 役割別ステータス")

role_configs = {
    "worker": {"name": "👷 Worker (Clarify)", "show": show_worker, "class": "role-worker"},
    "builder": {"name": "🏗️ Builder (Commit)", "show": show_builder, "class": "role-builder"},
    "scout": {"name": "🔍 Scout (Inspector)", "show": show_scout, "class": "role-scout"},
    "queen": {"name": "👑 Queen (Reviewer)", "show": show_queen, "class": "role-queen"},
    "optimizer": {"name": "⚡ Optimizer", "show": show_optimizer, "class": "role-optimizer"},
    "other": {"name": "❓ Other", "show": show_other, "class": ""},
}

categorized = status["categorized"]

for role, config in role_configs.items():
    if not config["show"]:
        continue
    
    if role not in categorized or not categorized[role]:
        continue
    
    role_stats = status["statistics"]["by_role"].get(role, {})
    
    with st.expander(f"{config['name']} - {role_stats.get('count', 0)}体", expanded=True):
        # 統計情報
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("アクティブ", role_stats.get("active", 0))
        with col2:
            st.metric("アイドル", role_stats.get("idle", 0))
        with col3:
            st.metric("異常", role_stats.get("stale", 0))
        with col4:
            avg_latency = role_stats.get("avg_latency_ms", 0)
            st.metric("平均レイテンシ", f"{avg_latency:.2f}ms")
        
        # ヘルススコア
        health_score = role_stats.get("health_score", 0.0)
        if health_score >= 0.8:
            health_status = "✅ 良好"
            health_class = "health-good"
        elif health_score >= 0.5:
            health_status = "⚠️ 注意"
            health_class = "health-warning"
        else:
            health_status = "❌ 要確認"
            health_class = "health-bad"
        
        st.markdown(f"**ヘルススコア**: <span class='{health_class}'>{health_status} ({health_score:.2f})</span>", unsafe_allow_html=True)
        
        # Mini一覧
        st.markdown("#### Mini一覧")
        mini_list = categorized[role]
        
        # テーブル表示
        import pandas as pd
        table_data = []
        for mini in mini_list:
            table_data.append({
                "Mini ID": mini["mini_id"],
                "ステータス": mini.get("status", "unknown"),
                "レイテンシ(ms)": f"{mini.get('delay_sec', 0) * 1000:.2f}",
                "稼働時間(時)": f"{mini.get('uptime_hours', 0):.2f}",
                "最終ハートビート": mini.get("last_heartbeat", "-"),
            })
        
        df = pd.DataFrame(table_data)
        
        # ステータスで色付け
        def color_status(val):
            if val == "active":
                return "background-color: #d4edda"
            elif val == "idle":
                return "background-color: #fff3cd"
            elif val == "stale":
                return "background-color: #f8d7da"
            return ""
        
        st.dataframe(
            df.style.applymap(color_status, subset=["ステータス"]),
            use_container_width=True,
            hide_index=True,
        )

st.markdown("---")

# サマリーレポート
st.subheader("📋 サマリーレポート")

if st.button("📄 レポート生成"):
    try:
        report = viewer.generate_summary_report()
        st.markdown(report)
        
        # ダウンロードボタン
        st.download_button(
            label="📥 レポートをダウンロード",
            data=report,
            file_name=f"swarm_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
            mime="text/markdown",
        )
    except Exception as e:
        st.error(f"❌ レポート生成に失敗しました: {e}")

# 自動更新
if auto_refresh:
    import time
    time.sleep(refresh_interval)
    st.rerun()

# フッター
st.markdown("---")
st.markdown(
    f"<div style='text-align: center; color: #6c757d;'>"
    f"最終更新: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    f"</div>",
    unsafe_allow_html=True
)












