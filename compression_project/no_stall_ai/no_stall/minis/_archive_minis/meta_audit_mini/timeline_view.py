"""timeline_view.py - Streamlit Resilience Monitor Dashboard"""

import pandas as pd
import streamlit as st
from pathlib import Path
from datetime import datetime, timedelta
import plotly.express as px
import plotly.graph_objects as go

# パス設定
BASE_PATH = Path(__file__).parent.parent.parent.parent.parent  # no_stall_aiまで
RESILIENCE_LOG_PATH = BASE_PATH / "logs" / "resilience_timeline.csv"

st.set_page_config(
    page_title="NoStall Resilience Monitor",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("🧭 NoStall Resilience Timeline Dashboard")
st.markdown("---")

# サイドバー設定
st.sidebar.header("⚙️ Settings")
time_range = st.sidebar.selectbox(
    "Time Range",
    ["All", "Last 24 hours", "Last 7 days", "Last 30 days"],
    index=0
)
threshold = st.sidebar.slider(
    "Health Threshold",
    min_value=0,
    max_value=100,
    value=85,
    help="Resilience Index below this value is considered unhealthy"
)

# データ読み込み
if not RESILIENCE_LOG_PATH.exists():
    st.warning("⚠️ No resilience data found yet. Run `/commander/audit/status` to generate data.")
    st.stop()

try:
    df = pd.read_csv(RESILIENCE_LOG_PATH)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp")
except Exception as e:
    st.error(f"❌ Error reading resilience data: {e}")
    st.stop()

if df.empty:
    st.warning("⚠️ No data available yet.")
    st.stop()

# 時間範囲フィルタ
if time_range == "Last 24 hours":
    cutoff = datetime.now() - timedelta(hours=24)
    df = df[df["timestamp"] >= cutoff]
elif time_range == "Last 7 days":
    cutoff = datetime.now() - timedelta(days=7)
    df = df[df["timestamp"] >= cutoff]
elif time_range == "Last 30 days":
    cutoff = datetime.now() - timedelta(days=30)
    df = df[df["timestamp"] >= cutoff]

if df.empty:
    st.warning(f"⚠️ No data available for the selected time range: {time_range}")
    st.stop()

# メトリクス計算
avg_resilience = df["resilience_index"].mean()
latest_resilience = df["resilience_index"].iloc[-1]
first_resilience = df["resilience_index"].iloc[0]
trend = latest_resilience - first_resilience
trend_symbol = "↑" if trend > 0 else "↓" if trend < 0 else "→"

avg_arc = df["arc_health_score"].mean()
avg_healing = df["self_healing_score"].mean()

# メトリクス表示
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        "Average Resilience",
        f"{avg_resilience:.2f}",
        f"{trend:+.2f}",
        delta_color="normal" if trend >= 0 else "inverse"
    )

with col2:
    st.metric(
        "Latest Resilience",
        f"{latest_resilience:.2f}",
        "Current"
    )

with col3:
    st.metric(
        "Avg ARC Health",
        f"{avg_arc:.2f}"
    )

with col4:
    st.metric(
        "Avg Self-Healing",
        f"{avg_healing:.2f}"
    )

st.markdown("---")

# メイングラフ
st.subheader("📈 Resilience Timeline")

# Plotlyでインタラクティブなグラフを作成
fig = go.Figure()

# ARC Health Score
fig.add_trace(go.Scatter(
    x=df["timestamp"],
    y=df["arc_health_score"],
    mode="lines+markers",
    name="ARC Health Score",
    line=dict(color="#1f77b4", width=2),
    marker=dict(size=4)
))

# Self-Healing Score
fig.add_trace(go.Scatter(
    x=df["timestamp"],
    y=df["self_healing_score"],
    mode="lines+markers",
    name="Self-Healing Score",
    line=dict(color="#ff7f0e", width=2),
    marker=dict(size=4)
))

# Resilience Index
fig.add_trace(go.Scatter(
    x=df["timestamp"],
    y=df["resilience_index"],
    mode="lines+markers",
    name="Resilience Index",
    line=dict(color="#2ca02c", width=3),
    marker=dict(size=5)
))

# 閾値ライン
fig.add_hline(
    y=threshold,
    line_dash="dash",
    line_color="red",
    annotation_text=f"Threshold ({threshold})",
    annotation_position="right"
)

# 健康ゾーン（85以上）
fig.add_hrect(
    y0=85,
    y1=100,
    fillcolor="green",
    opacity=0.1,
    layer="below",
    line_width=0,
    annotation_text="Healthy Zone",
    annotation_position="top left"
)

# 警戒ゾーン（60-85）
fig.add_hrect(
    y0=60,
    y1=85,
    fillcolor="yellow",
    opacity=0.1,
    layer="below",
    line_width=0,
    annotation_text="Warning Zone",
    annotation_position="top left"
)

# 危険ゾーン（60未満）
fig.add_hrect(
    y0=0,
    y1=60,
    fillcolor="red",
    opacity=0.1,
    layer="below",
    line_width=0,
    annotation_text="Critical Zone",
    annotation_position="top left"
)

fig.update_layout(
    height=500,
    xaxis_title="Timestamp",
    yaxis_title="Score",
    hovermode="x unified",
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    template="plotly_white"
)

st.plotly_chart(fig, use_container_width=True)

# 統計情報
col1, col2 = st.columns(2)

with col1:
    st.subheader("📊 Statistics")
    
    stats_data = {
        "Metric": [
            "Total Records",
            "Time Span",
            "Min Resilience",
            "Max Resilience",
            "Std Deviation"
        ],
        "Value": [
            len(df),
            f"{(df['timestamp'].max() - df['timestamp'].min()).total_seconds() / 3600:.1f} hours",
            f"{df['resilience_index'].min():.2f}",
            f"{df['resilience_index'].max():.2f}",
            f"{df['resilience_index'].std():.2f}"
        ]
    }
    st.dataframe(pd.DataFrame(stats_data), use_container_width=True, hide_index=True)

with col2:
    st.subheader("🔍 Latest Reading")
    
    latest = df.iloc[-1]
    latest_data = {
        "Metric": [
            "Timestamp",
            "ARC Health Score",
            "Self-Healing Score",
            "Resilience Index",
            "Status"
        ],
        "Value": [
            latest["timestamp"].strftime("%Y-%m-%d %H:%M:%S"),
            f"{latest['arc_health_score']:.2f}",
            f"{latest['self_healing_score']:.2f}",
            f"{latest['resilience_index']:.2f}",
            "✅ Healthy" if latest["resilience_index"] >= threshold else "⚠️ Warning"
        ]
    }
    st.dataframe(pd.DataFrame(latest_data), use_container_width=True, hide_index=True)

st.markdown("---")

# 異常検知
st.subheader("🚨 Anomaly Detection")

low_points = df[df["resilience_index"] < threshold]

if not low_points.empty:
    st.error(f"⚠️ **{len(low_points)} Low Resilience events detected!** (Below {threshold})")
    
    # 異常ポイントの詳細
    anomaly_df = low_points[["timestamp", "arc_health_score", "self_healing_score", "resilience_index"]].copy()
    anomaly_df["timestamp"] = anomaly_df["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
    st.dataframe(anomaly_df, use_container_width=True, hide_index=True)
    
    # 異常ポイントをグラフに表示
    if len(low_points) > 0:
        st.subheader("📍 Anomaly Points on Timeline")
        fig_anomaly = go.Figure()
        
        fig_anomaly.add_trace(go.Scatter(
            x=df["timestamp"],
            y=df["resilience_index"],
            mode="lines",
            name="Resilience Index",
            line=dict(color="#2ca02c", width=2)
        ))
        
        fig_anomaly.add_trace(go.Scatter(
            x=low_points["timestamp"],
            y=low_points["resilience_index"],
            mode="markers",
            name="Anomaly Points",
            marker=dict(color="red", size=10, symbol="x")
        ))
        
        fig_anomaly.add_hline(
            y=threshold,
            line_dash="dash",
            line_color="red",
            annotation_text=f"Threshold ({threshold})"
        )
        
        fig_anomaly.update_layout(
            height=300,
            xaxis_title="Timestamp",
            yaxis_title="Resilience Index",
            template="plotly_white"
        )
        
        st.plotly_chart(fig_anomaly, use_container_width=True)
else:
    st.success(f"✅ All systems operating within healthy range (≥ {threshold}).")

st.markdown("---")

# 拡張機能：日別・週別平均
st.subheader("📅 Time-based Analysis")

tab1, tab2, tab3 = st.tabs(["Daily Average", "Weekly Average", "Self-Healing Trend"])

with tab1:
    df_daily = df.copy()
    df_daily["date"] = df_daily["timestamp"].dt.date
    daily_avg = df_daily.groupby("date").agg({
        "resilience_index": "mean",
        "arc_health_score": "mean",
        "self_healing_score": "mean"
    }).reset_index()
    
    if not daily_avg.empty:
        fig_daily = px.line(
            daily_avg,
            x="date",
            y=["resilience_index", "arc_health_score", "self_healing_score"],
            title="Daily Average Scores",
            labels={"value": "Score", "date": "Date"}
        )
        fig_daily.update_layout(height=400, template="plotly_white")
        st.plotly_chart(fig_daily, use_container_width=True)
        
        st.dataframe(daily_avg, use_container_width=True, hide_index=True)
    else:
        st.info("Not enough data for daily analysis.")

with tab2:
    df_weekly = df.copy()
    df_weekly["week"] = df_weekly["timestamp"].dt.to_period("W").astype(str)
    weekly_avg = df_weekly.groupby("week").agg({
        "resilience_index": "mean",
        "arc_health_score": "mean",
        "self_healing_score": "mean"
    }).reset_index()
    
    if not weekly_avg.empty and len(weekly_avg) > 1:
        fig_weekly = px.line(
            weekly_avg,
            x="week",
            y=["resilience_index", "arc_health_score", "self_healing_score"],
            title="Weekly Average Scores",
            labels={"value": "Score", "week": "Week"}
        )
        fig_weekly.update_layout(height=400, template="plotly_white")
        st.plotly_chart(fig_weekly, use_container_width=True)
        
        st.dataframe(weekly_avg, use_container_width=True, hide_index=True)
    else:
        st.info("Not enough data for weekly analysis.")

with tab3:
    # Self-Healing Scoreの改善推移ヒストグラム
    if len(df) > 1:
        healing_changes = df["self_healing_score"].diff().dropna()
        
        fig_healing = go.Figure()
        fig_healing.add_trace(go.Histogram(
            x=healing_changes,
            nbinsx=20,
            name="Self-Healing Score Changes",
            marker_color="#ff7f0e"
        ))
        fig_healing.add_vline(
            x=0,
            line_dash="dash",
            line_color="red",
            annotation_text="No Change"
        )
        fig_healing.update_layout(
            title="Self-Healing Score Improvement Distribution",
            xaxis_title="Score Change",
            yaxis_title="Frequency",
            height=400,
            template="plotly_white"
        )
        st.plotly_chart(fig_healing, use_container_width=True)
        
        st.metric(
            "Average Improvement per Reading",
            f"{healing_changes.mean():+.2f}",
            f"Total: {healing_changes.sum():+.2f}"
        )
    else:
        st.info("Not enough data for self-healing trend analysis.")

st.markdown("---")
st.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Data source: {RESILIENCE_LOG_PATH}")

