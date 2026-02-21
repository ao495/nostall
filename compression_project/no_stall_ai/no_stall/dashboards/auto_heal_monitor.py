"""
auto_heal_monitor.py - Auto-Heal Monitor Dashboard

ErrorDetectMini + Auto-Heal の挙動を可視化するStreamlitダッシュボード
"""
import json
import streamlit as st
from pathlib import Path
import pandas as pd
from datetime import datetime, timedelta
import sys

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[2]  # compression_projectまで
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

st.set_page_config(
    page_title="Auto-Heal Monitor",
    layout="wide",
)

st.title("🩹 Auto-Heal Monitor（自己修復モニター）")
st.caption("ErrorDetectMini + Auto-Heal の挙動を可視化します。")

# ===== パス設定 =====
ERROR_HISTORY_PATH = (
    BASE
    / "no_stall_ai"
    / "no_stall"
    / "minis"
    / "error_detect_mini"
    / "error_history.jsonl"
)


def load_error_events(days: int = None) -> pd.DataFrame:
    """error_history.jsonl から DataFrame を読み込み"""
    if not ERROR_HISTORY_PATH.exists():
        return pd.DataFrame()

    records = []
    try:
        with ERROR_HISTORY_PATH.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                    records.append(rec)
                except json.JSONDecodeError:
                    continue
    except Exception as e:
        st.error(f"ログ読み込みエラー: {e}")
        return pd.DataFrame()

    if not records:
        return pd.DataFrame()

    df = pd.DataFrame(records)
    # timestamp を datetime に変換
    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
        df = df.dropna(subset=["timestamp"])
        df = df.sort_values("timestamp")

        # 期間フィルタ
        if days is not None:
            cutoff = datetime.now() - timedelta(days=days)
            df = df[df["timestamp"] >= cutoff]

    return df


# ===== データ読み込み =====
col_period, col_dummy = st.columns([1, 3])
with col_period:
    days = st.slider(
        "表示期間（日）",
        min_value=1,
        max_value=30,
        value=7,
        step=1,
        help="直近何日分のエラー・自己修復履歴を表示するか",
    )

df = load_error_events(days=days)

if df.empty:
    st.info("まだ error_history.jsonl にデータがありません。ErrorDetectMini にエラーを送ってから再度開いてください。")
    st.stop()

# 基本カラム整形
if "error_type" not in df.columns:
    df["error_type"] = "unknown"
if "source" not in df.columns:
    df["source"] = "unknown"
if "mode" not in df.columns:
    df["mode"] = "safe"
if "auto_heal_attempted" not in df.columns:
    df["auto_heal_attempted"] = False
if "auto_heal_success" not in df.columns:
    df["auto_heal_success"] = False

# ===== フィルタ =====
with st.expander("🔍 絞り込みフィルタ", expanded=True):
    col1, col2, col3 = st.columns(3)

    with col1:
        sources = ["(すべて)"] + sorted(df["source"].dropna().unique().tolist())
        selected_source = st.selectbox("ソース", sources)

    with col2:
        error_types = ["(すべて)"] + sorted(df["error_type"].dropna().unique().tolist())
        selected_error_type = st.selectbox("エラータイプ", error_types)

    with col3:
        mode_opts = ["(すべて)", "safe", "auto"]
        selected_mode = st.selectbox("モード", mode_opts)

filtered = df.copy()
if selected_source != "(すべて)":
    filtered = filtered[filtered["source"] == selected_source]
if selected_error_type != "(すべて)":
    filtered = filtered[filtered["error_type"] == selected_error_type]
if selected_mode != "(すべて)":
    filtered = filtered[filtered["mode"] == selected_mode]

if filtered.empty:
    st.warning("条件に一致するデータがありません。フィルタ条件を緩めてください。")
    st.stop()

# ===== サマリーメトリクス =====
st.subheader("📊 サマリー")

total_errors = len(filtered)
auto_attempts = int(filtered["auto_heal_attempted"].sum())
auto_success = int(filtered["auto_heal_success"].sum())
success_rate = (auto_success / auto_attempts * 100) if auto_attempts > 0 else 0.0
unique_error_types = filtered["error_type"].nunique()

# 平均修復時間
if "auto_heal_latency_ms" in filtered.columns:
    lat_series = pd.to_numeric(filtered["auto_heal_latency_ms"], errors="coerce").dropna()
    avg_latency_ms = lat_series.mean() if not lat_series.empty else None
else:
    avg_latency_ms = None

col1, col2, col3, col4 = st.columns(4)
with col1:
    st.metric("総エラー数", total_errors)
with col2:
    st.metric("Auto-Heal実行数", auto_attempts)
with col3:
    st.metric("Auto-Heal成功率", f"{success_rate:.1f} %")
with col4:
    if avg_latency_ms is not None:
        st.metric("平均修復時間", f"{avg_latency_ms/1000:.2f} 秒")
    else:
        st.metric("平均修復時間", "―")

st.caption(f"ユニークなエラータイプ: {unique_error_types} 種類")

# ===== 時系列グラフ（エラー件数） =====
st.subheader("📈 時系列：エラー / Auto-Heal の推移")

ts_df = filtered.copy()
if "timestamp" in ts_df.columns:
    ts_df["date"] = ts_df["timestamp"].dt.floor("H")  # 1時間単位
    counts = ts_df.groupby("date").agg(
        total=("error_type", "count"),
        auto=("auto_heal_attempted", "sum"),
        success=("auto_heal_success", "sum"),
    )
    st.line_chart(counts, height=250)

# ===== 種類別統計 =====
st.subheader("📊 エラータイプ別の統計")
type_stats = filtered.groupby("error_type").agg(
    total=("error_type", "count"),
    auto=("auto_heal_attempted", "sum"),
    success=("auto_heal_success", "sum"),
)
type_stats["success_rate"] = type_stats.apply(
    lambda row: (row["success"] / row["auto"] * 100) if row["auto"] > 0 else 0.0,
    axis=1,
)

# 要約あり/なしの統計も追加
if "clarified_meaning" in filtered.columns:
    type_stats["with_clarify"] = filtered.groupby("error_type").apply(
        lambda x: (x["clarified_meaning"].notna() & 
                  ~x["clarified_meaning"].isin(["ClarifyMini未接続", "ClarifyMini連携エラー"])).sum()
    )

st.dataframe(type_stats.sort_values("total", ascending=False), use_container_width=True)

st.bar_chart(type_stats[["total"]], height=200)

# ===== 最近のイベント一覧 =====
st.subheader("📋 最近のエラー・自己修復イベント")

show_n = st.slider("表示件数", min_value=5, max_value=100, value=20, step=5)
recent = filtered.sort_values("timestamp", ascending=False).head(show_n) if "timestamp" in filtered.columns else filtered.head(show_n)

for idx, row in recent.iterrows():
    auto_status = "✅" if row.get("auto_heal_success", False) else ("▶️" if row.get("auto_heal_attempted", False) else "―")
    timestamp_str = row.get("timestamp", "N/A")
    if pd.notna(timestamp_str) and isinstance(timestamp_str, pd.Timestamp):
        timestamp_str = timestamp_str.strftime("%Y-%m-%d %H:%M:%S")
    
    with st.expander(
        f"[{timestamp_str}] {row.get('error_type', 'unknown')} / mode={row.get('mode', 'unknown')} / "
        f"auto={auto_status}"
    ):
        st.write("**ソース:**", row.get("source", "unknown"))
        
        # ClarifyMiniによる要約を表示
        clarified_meaning = row.get("clarified_meaning", "")
        if clarified_meaning and clarified_meaning not in ["ClarifyMini未接続", "ClarifyMini連携エラー"]:
            st.write("**📝 意味（ClarifyMini要約）:**")
            st.info(clarified_meaning)
        
        st.write("**エラーメッセージ:**")
        error_msg = row.get("error_message", "")
        if error_msg:
            st.code(error_msg[:1000] if len(str(error_msg)) > 1000 else str(error_msg))

        suggestion = row.get("suggestion", {}) or {}
        if suggestion:
            st.write("**提案された修復案:**")
            st.json(suggestion)

        st.write(
            f"**Auto-Heal:** 実行={bool(row.get('auto_heal_attempted', False))}, "
            f"成功={bool(row.get('auto_heal_success', False))}, "
            f"時間={row.get('auto_heal_latency_ms', '―')} ms"
        )

        actions = row.get("auto_heal_actions") or []
        if actions:
            st.write("**実行アクション:**")
            for act in actions:
                st.markdown(f"- `{act}`")

