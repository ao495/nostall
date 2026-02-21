"""
reasoning_log_viewer.py - Reasoning Log Viewer Dashboard

NoStallの思考トレースを可視化するStreamlitダッシュボード
"""

import json
import streamlit as st
from pathlib import Path
import pandas as pd
from datetime import datetime, timedelta
import sys
import requests
from typing import List, Dict, Any, Optional
import time

import plotly.graph_objects as go

from no_stall_ai.no_stall.utils.self_evaluator import compute_adaptive_stability_index, is_safe_mode
from no_stall_ai.no_stall.meta_time_policy import TimeAwarePolicy
from no_stall_ai.no_stall.minis.aggregator_mini.transition_tracker import (
    TransitionTracker,
)
from no_stall_ai.no_stall.utils.avoidance_log_parser import (
    load_route_avoidance_logs,
)

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[2]  # compression_projectまで
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

st.set_page_config(page_title="Reasoning Log Viewer", layout="wide")

st.title("🧠 Reasoning Log Viewer")
st.caption("NoStallの思考トレースとCommanderの意思決定・進化傾向を可視化します。")

# パス設定
REASONING_LOG_DIR = (
    BASE / "no_stall_ai" / "no_stall" / "minis" / "reasoning_log_mini" / "reasoning_logs"
)

# Commander Policy / DriftTrend ログ
POLICY_LOG_PATH = BASE / "logs" / "dashboard" / "commander_policy.jsonl"
DRIFT_LOG_PATH = BASE / "logs" / "drift_trend.jsonl"


def load_reasoning_logs(date: Optional[str] = None, days: int = 7) -> List[Dict[str, Any]]:
    """
    指定日または過去N日分のログを読み込む
    
    Args:
        date: 日付文字列（YYYY-MM-DD形式）、Noneの場合は過去N日分
        days: 過去何日分を読み込むか（dateがNoneの場合）
    
    Returns:
        ログレコードのリスト
    """
    records = []
    
    try:
        if date:
            # 指定日のログを読み込む
            log_file = REASONING_LOG_DIR / f"{date}.jsonl"
            if log_file.exists():
                with open(log_file, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.strip():
                            try:
                                records.append(json.loads(line))
                            except json.JSONDecodeError:
                                continue
        else:
            # 過去N日分のログを読み込む
            for i in range(days):
                target_date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
                log_file = REASONING_LOG_DIR / f"{target_date}.jsonl"
                if log_file.exists():
                    with open(log_file, "r", encoding="utf-8") as f:
                        for line in f:
                            if line.strip():
                                try:
                                    records.append(json.loads(line))
                                except json.JSONDecodeError:
                                    continue
        
        # タイムスタンプでソート（新しい順）
        records.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return records
        
    except Exception as e:
        st.error(f"ログ読み込みエラー: {e}")
        return []


@st.cache_data
def load_commander_policy() -> pd.DataFrame:
    """Commander Policyログを読み込んでDataFrame化"""
    if not POLICY_LOG_PATH.exists():
        return pd.DataFrame()
    records = []
    try:
        with open(POLICY_LOG_PATH, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                    # llm_client.py のログ形式に対応: {"event": "llm_call", "time": "...", "data": {...}}
                    data = rec.get("data", {})
                    # タイムスタンプの取得（time フィールドを優先、次に data.timestamp）
                    ts = rec.get("time") or data.get("timestamp")
                    if ts:
                        try:
                            # ISO形式のタイムスタンプを datetime に変換
                            if isinstance(ts, str):
                                data["event_time"] = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                            else:
                                continue
                        except Exception:
                            continue
                    else:
                        continue
                    # レコードに追加（data の内容をそのまま使用）
                    records.append(data)
                except json.JSONDecodeError:
                    continue
        if not records:
            return pd.DataFrame()
        df = pd.DataFrame(records)
        # event_time でソート（新しい順）
        if "event_time" in df.columns:
            df = df.sort_values("event_time", ascending=False)
        return df
    except Exception as e:
        st.error(f"Commander Policyログ読み込みエラー: {e}")
        return pd.DataFrame()


@st.cache_data
def load_drift_trend() -> pd.DataFrame:
    """DriftTrendログを読み込んでDataFrame化"""
    if not DRIFT_LOG_PATH.exists():
        return pd.DataFrame()
    records = []
    try:
        with open(DRIFT_LOG_PATH, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                    ts = rec.get("time") or rec.get("timestamp")
                    if ts:
                        try:
                            rec["event_time"] = datetime.fromisoformat(ts)
                        except Exception:
                            continue
                    else:
                        continue
                    records.append(rec)
                except json.JSONDecodeError:
                    continue
        if not records:
            return pd.DataFrame()
        df = pd.DataFrame(records)
        return df
    except Exception as e:
        st.error(f"DriftTrendログ読み込みエラー: {e}")
        return pd.DataFrame()


def extract_outcome_status(outcome: Any) -> str:
    """outcomeから成功/失敗ステータスを抽出"""
    if outcome is None:
        return "unknown"
    
    if isinstance(outcome, dict):
        # dictの場合、statusやresultキーを確認
        status = outcome.get("status", outcome.get("result", ""))
        if isinstance(status, str):
            status_lower = status.lower()
            if "success" in status_lower or "ok" in status_lower:
                return "success"
            elif "error" in status_lower or "fail" in status_lower:
                return "failure"
    elif isinstance(outcome, str):
        outcome_lower = outcome.lower()
        if "success" in outcome_lower or "ok" in outcome_lower or "+" in outcome_lower:
            return "success"
        elif "error" in outcome_lower or "fail" in outcome_lower:
            return "failure"
    
    return "unknown"


##############################
# サイドバー（Reasoning共通）
##############################
with st.sidebar:
    st.header("📅 フィルタ")
    
    # 日付選択
    view_mode = st.radio(
        "表示モード",
        ["今日", "過去7日間", "指定日"],
        help="ログの表示期間を選択"
    )
    
    selected_date = None
    days = 7
    
    if view_mode == "今日":
        selected_date = datetime.now().strftime("%Y-%m-%d")
        days = 1
    elif view_mode == "過去7日間":
        selected_date = None
        days = 7
    else:
        selected_date = st.date_input("日付を選択", value=datetime.now())
        if selected_date:
            selected_date = selected_date.strftime("%Y-%m-%d")
            days = 1
    
    st.divider()
    
    # Miniフィルタ
    st.header("🔍 フィルタ")
    
    # まず全ログを読み込んでMini一覧を取得
    all_logs = load_reasoning_logs(date=selected_date, days=days)
    if all_logs:
        unique_minis = sorted(set(log.get("mini", "Unknown") for log in all_logs))
        selected_minis = st.multiselect(
            "Miniでフィルタ",
            unique_minis,
            default=unique_minis,
            help="表示するMiniを選択"
        )
        
        unique_tasks = sorted(set(log.get("task", "Unknown") for log in all_logs))
        selected_tasks = st.multiselect(
            "タスクでフィルタ",
            unique_tasks,
            default=unique_tasks,
            help="表示するタスクを選択"
        )
    else:
        selected_minis = []
        selected_tasks = []
    
    st.divider()
    
    # 統計情報
    st.header("📊 統計")
    if all_logs:
        st.metric("総ログ数", len(all_logs))
        st.metric("Mini数", len(unique_minis))
        st.metric("タスク数", len(unique_tasks))
    else:
        st.info("ログがありません")

    st.divider()

    # 更新設定（Evolution Timeline 用）
    st.header("🔄 更新設定")
    st.caption("Evolution Timeline タブの自動更新を制御します。")

    auto_refresh = st.checkbox(
        "Auto refresh (Evolution Timeline)",
        value=False,
        key="evo_auto_refresh",
        help="ONにすると指定秒数ごとにEvolution Timelineタブが自動更新されます。",
    )
    refresh_interval = st.slider(
        "Refresh interval (sec)",
        5,
        60,
        15,
        5,
        key="evo_refresh_interval",
        help="自動更新の間隔（秒）",
    )


##############################
# タブ構成
##############################
tabs = st.tabs(
    [
        "Reasoning Logs",
        "Commander Policy View",
        "Evolution View",
        "Evolution Timeline",
    ]
)

##############################
# タブ1: Reasoning Logs（既存）
##############################
with tabs[0]:
    # メインコンテンツ
    if not REASONING_LOG_DIR.exists():
        st.warning(f"ログディレクトリが見つかりません: {REASONING_LOG_DIR}")
        st.info("ReasoningLogMiniが起動し、ログが生成されるまでお待ちください。")
    else:
        # ログ読み込み
        logs = load_reasoning_logs(date=selected_date, days=days)
        
        # フィルタ適用
        if logs:
            filtered_logs = [
                log for log in logs
                if log.get("mini", "Unknown") in selected_minis
                and log.get("task", "Unknown") in selected_tasks
            ]
        else:
            filtered_logs = []
        
        if not filtered_logs:
            st.info("表示するログがありません。フィルタ条件を変更するか、別の日付を選択してください。")
        else:
            # データフレームに変換
            df = pd.DataFrame(filtered_logs)
            if "timestamp" in df.columns:
                df["timestamp"] = pd.to_datetime(df["timestamp"])
            if "outcome" in df.columns:
                df["outcome_status"] = df["outcome"].apply(extract_outcome_status)
            else:
                df["outcome_status"] = "unknown"
            
            # ================================
            # 📈 統計セクション
            # ================================
            st.header("📈 統計")
            
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("表示件数", len(filtered_logs))
            with col2:
                mini_counts = df["mini"].value_counts()
                st.metric("Mini種類", len(mini_counts))
            with col3:
                task_counts = df["task"].value_counts()
                st.metric("タスク種類", len(task_counts))
            with col4:
                success_count = len(df[df["outcome_status"] == "success"])
                success_rate = (success_count / len(df) * 100) if len(df) > 0 else 0
                st.metric("成功率", f"{success_rate:.1f}%")
            
            st.divider()
            
            # ================================
            # 📊 Mini別・タスク別グラフ
            # ================================
            col1, col2 = st.columns(2)
            
            with col1:
                st.subheader("🧩 Mini別実行数")
                if "mini" in df.columns:
                    mini_counts = df["mini"].value_counts()
                    st.bar_chart(mini_counts)
            
            with col2:
                st.subheader("⚙️ タスク別実行数")
                if "task" in df.columns:
                    task_counts = df["task"].value_counts()
                    st.bar_chart(task_counts)
            
            st.divider()
            
            # ================================
            # 📈 成功率トレンド
            # ================================
            st.subheader("📈 成功率トレンド")
            
            if "timestamp" in df.columns and "outcome_status" in df.columns:
                # 時系列でグループ化（1時間単位）
                df["hour"] = df["timestamp"].dt.floor("H")
                hourly_stats = df.groupby("hour").agg({
                    "outcome_status": lambda x: (x == "success").sum() / len(x) * 100
                }).reset_index()
                hourly_stats.columns = ["timestamp", "success_rate"]
                
                st.line_chart(hourly_stats.set_index("timestamp")["success_rate"], height=300)
            
            st.divider()
            
            # ================================
            # 📋 最近の思考トレース一覧
            # ================================
            st.header("📋 最近の思考トレース")
            
            # 表示件数選択
            display_limit = st.slider("表示件数", 10, 100, 20, 10)
            
            # テーブル表示用のデータ準備
            display_df = df.head(display_limit).copy()
            if "timestamp" in display_df.columns:
                display_df["timestamp_str"] = display_df["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
            else:
                display_df["timestamp_str"] = "N/A"
            
            # テーブル表示
            for idx, row in display_df.iterrows():
                with st.expander(
                    f"🔹 [{row['mini']}] {row['task']} - {row['timestamp_str']}",
                    expanded=False
                ):
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.write("**📥 入力**")
                        input_data = row.get("input", {})
                        if isinstance(input_data, dict):
                            st.json(input_data)
                        else:
                            st.write(str(input_data)[:500])
                    
                    with col2:
                        st.write("**📤 結果**")
                        result_data = row.get("result", {})
                        if isinstance(result_data, dict):
                            st.json(result_data)
                        else:
                            st.write(str(result_data)[:500])
                    
                    # Decision表示
                    if row.get("decision"):
                        st.write("**🧠 判断**")
                        decision = row.get("decision")
                        if isinstance(decision, dict):
                            st.json(decision)
                        else:
                            st.write(str(decision))
                    
                    # Outcome表示
                    if row.get("outcome"):
                        st.write("**📊 アウトカム**")
                        outcome = row.get("outcome")
                        if isinstance(outcome, dict):
                            st.json(outcome)
                        else:
                            st.write(str(outcome))
                    
                    # Context表示
                    if row.get("context"):
                        st.write("**🔗 コンテキスト**")
                        context = row.get("context", {})
                        if isinstance(context, dict):
                            st.json(context)
                        else:
                            st.write(str(context))
                    
                    # 全文表示（JSON形式）
                    st.write("**📄 全文（JSON）**")
                    try:
                        row_dict = {k: v for k, v in row.items() if pd.notna(v)}
                        st.code(json.dumps(row_dict, ensure_ascii=False, indent=2, default=str), language="json")
                    except Exception as e:
                        st.error(f"JSON変換エラー: {e}")
            
            st.divider()
            
            # ================================
            # 📊 詳細統計
            # ================================
            st.header("📊 詳細統計")
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.subheader("Mini別成功率")
                if "mini" in df.columns and "outcome_status" in df.columns:
                    mini_success = df.groupby("mini").agg({
                        "outcome_status": lambda x: (x == "success").sum() / len(x) * 100
                    }).reset_index()
                    mini_success.columns = ["mini", "success_rate"]
                    st.bar_chart(mini_success.set_index("mini")["success_rate"])
            
            with col2:
                st.subheader("タスク別成功率")
                if "task" in df.columns and "outcome_status" in df.columns:
                    task_success = df.groupby("task").agg({
                        "outcome_status": lambda x: (x == "success").sum() / len(x) * 100
                    }).reset_index()
                    task_success.columns = ["task", "success_rate"]
                    st.bar_chart(task_success.set_index("task")["success_rate"])
            
            # 時系列グラフ（Mini別）
            st.subheader("📈 Mini別実行タイムライン")
            if "timestamp" in df.columns and "mini" in df.columns:
                timeline_df = df[["timestamp", "mini"]].copy()
                timeline_df["count"] = 1
                timeline_df = timeline_df.groupby([pd.Grouper(key="timestamp", freq="H"), "mini"]).count().reset_index()
                timeline_df = timeline_df.pivot(index="timestamp", columns="mini", values="count").fillna(0)
                st.line_chart(timeline_df, height=300)

##############################
# タブ2: Commander Policy View
##############################
with tabs[1]:
    st.subheader("🧭 Commander Policy View")
    st.caption("LLM呼び出し履歴（Safe/Adaptiveモード、温度・レイテンシ、Mini別稼働率）を可視化します。")

    df_policy = load_commander_policy()
    if df_policy.empty:
        st.info("LLM呼び出しログがまだありません。`llm_client.py` でLLM呼び出しが行われると表示されます。")
    else:
        # フィルタ
        colf1, colf2, colf3 = st.columns(3)
        with colf1:
            mini_filter = st.selectbox(
                "Miniフィルタ",
                ["All"] + sorted(df_policy["mini_name"].dropna().unique()) if "mini_name" in df_policy.columns else ["All"]
            )
        with colf2:
            mode_filter = st.selectbox(
                "Modeフィルタ",
                ["All", "SAFE", "ADAPTIVE"]
            )
        with colf3:
            model_filter = st.selectbox(
                "Modelフィルタ",
                ["All"] + sorted(df_policy["model"].dropna().unique()) if "model" in df_policy.columns else ["All"]
            )

        df_view = df_policy.copy()
        if mini_filter != "All" and "mini_name" in df_view.columns:
            df_view = df_view[df_view["mini_name"] == mini_filter]
        if mode_filter != "All" and "mode" in df_view.columns:
            df_view = df_view[df_view["mode"] == mode_filter]
        if model_filter != "All" and "model" in df_view.columns:
            df_view = df_view[df_view["model"] == model_filter]

        if df_view.empty:
            st.info("フィルタ条件に一致するログがありません。")
        else:
            # === サマリーメトリクス ===
            st.subheader("📊 サマリー")
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                safe_count = len(df_view[df_view.get("mode", "") == "SAFE"]) if "mode" in df_view.columns else 0
                adaptive_count = len(df_view[df_view.get("mode", "") == "ADAPTIVE"]) if "mode" in df_view.columns else 0
                total = len(df_view)
                safe_ratio = (safe_count / total * 100) if total > 0 else 0
                st.metric("SAFE比率", f"{safe_ratio:.1f}%", f"{safe_count}/{total}")
            
            with col2:
                adaptive_ratio = (adaptive_count / total * 100) if total > 0 else 0
                st.metric("ADAPTIVE比率", f"{adaptive_ratio:.1f}%", f"{adaptive_count}/{total}")
            
            with col3:
                success_count = len(df_view[df_view.get("success", False) == True]) if "success" in df_view.columns else 0
                success_rate = (success_count / total * 100) if total > 0 else 0
                st.metric("成功率", f"{success_rate:.1f}%", f"{success_count}/{total}")
            
            with col4:
                avg_latency = df_view["latency_ms"].mean() if "latency_ms" in df_view.columns else 0
                st.metric("平均レイテンシ", f"{avg_latency:.1f}ms")

            st.divider()

            # === モード別・モデル別使用回数バー ===
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("#### モード別呼び出し回数")
                if "mode" in df_view.columns:
                    mode_counts = df_view["mode"].value_counts()
                    # 色分け: SAFE=青、ADAPTIVE=オレンジ
                    mode_colors = {"SAFE": "#1f77b4", "ADAPTIVE": "#ff7f0e"}
                    st.bar_chart(mode_counts)
                else:
                    st.info("モード情報がありません")
            
            with col2:
                st.markdown("#### モデル別使用回数")
                if "model" in df_view.columns:
                    model_counts = df_view["model"].value_counts()
                    st.bar_chart(model_counts)
                else:
                    st.info("モデル情報がありません")

            st.divider()

            # === 温度・レイテンシ折れ線（時系列） ===
            st.subheader("📈 温度・レイテンシ推移")
            if "event_time" in df_view.columns and "temperature" in df_view.columns and "latency_ms" in df_view.columns:
                df_line = df_view.sort_values("event_time").copy()
                df_line = df_line[["event_time", "temperature", "latency_ms"]].dropna()
                if not df_line.empty:
                    df_line = df_line.set_index("event_time")
                    st.line_chart(df_line, use_container_width=True, height=300)
                else:
                    st.info("温度・レイテンシデータがありません。")
            else:
                st.info("時系列データが不足しています。")

            st.divider()

            # === Mini別稼働率バー ===
            st.subheader("🧩 Mini別稼働率")
            if "mini_name" in df_view.columns:
                mini_counts = df_view["mini_name"].value_counts()
                mini_counts_df = pd.DataFrame({
                    "Mini": mini_counts.index,
                    "呼び出し回数": mini_counts.values
                })
                st.bar_chart(mini_counts_df.set_index("Mini"), use_container_width=True, height=300)
            else:
                st.info("Mini情報がありません")

            st.divider()

            # === 詳細テーブル ===
            st.subheader("📋 呼び出し詳細")
            display_cols = ["event_time", "mode", "mini_name", "model", "temperature", "latency_ms", "success", "policy_score"]
            display_cols = [c for c in display_cols if c in df_view.columns]
            df_display = df_view[display_cols].sort_values("event_time", ascending=False) if "event_time" in df_view.columns else df_view[display_cols]
            st.dataframe(df_display, use_container_width=True, height=300)

##############################
# タブ3: Evolution View
##############################
with tabs[2]:
    st.subheader("🔄 Evolution View")
    st.caption("Commanderの選択傾向とMiniの意味ドリフト推移を重ねて観察します。")

    # Adaptive Stability Index と Commanderモード表示
    try:
        asi = compute_adaptive_stability_index()
        mode_safe = is_safe_mode()
        mode_label = "SAFE" if mode_safe else "ADAPTIVE"
        col_m1, col_m2 = st.columns(2)
        with col_m1:
            st.metric("Adaptive Stability Index (ASI)", asi)
        with col_m2:
            st.metric("Commander Mode", mode_label)
    except Exception as e:
        st.warning(f"ASI / モード計算に失敗しました: {e}")

    df_policy = load_commander_policy()
    df_drift = load_drift_trend()

    if df_policy.empty or df_drift.empty:
        st.info("Commander Policy または DriftTrend のログが不足しています。両方のログが蓄積されると表示されます。")
    else:
        # Miniフィルタ
        minis_policy = set(df_policy.get("selected_mini", []))
        minis_drift = set(df_drift.get("mini_id", []))
        minis_all = sorted(minis_policy.union(minis_drift))

        mini_sel = st.multiselect("対象Miniを選択", minis_all, default=minis_all)

        if not mini_sel:
            st.info("少なくとも1つのMiniを選択してください。")
        else:
            # Commander側: Miniごとのpolicy_score平均（時間推移）
            dfp = df_policy[df_policy["selected_mini"].isin(mini_sel)].copy()
            dfd = df_drift[df_drift["mini_id"].isin(mini_sel)].copy()

            # 時系列整形
            dfp = dfp.sort_values("event_time")
            dfd = dfd.sort_values("event_time")

            col_e1, col_e2 = st.columns(2)

            with col_e1:
                st.markdown("**Commander Policyスコア推移（Mini別）**")
                if not dfp.empty:
                    dfp_chart = dfp[["event_time", "selected_mini", "policy_score"]].copy()
                    dfp_chart = dfp_chart.rename(columns={"selected_mini": "mini_id"})
                    # ピボットしてMini別の線グラフにする
                    dfp_wide = dfp_chart.pivot_table(
                        index="event_time", columns="mini_id", values="policy_score", aggfunc="mean"
                    )
                    st.line_chart(
                        dfp_wide,
                        height=300,
                        use_container_width=True,
                    )
                else:
                    st.info("選択されたMiniに対するCommander Policyログがありません。")

            with col_e2:
                st.markdown("**Driftスコア推移（Mini別）**")
                if not dfd.empty and "drift_score" in dfd.columns:
                    dfd_chart = dfd[["event_time", "mini_id", "drift_score"]].copy()
                    dfd_wide = dfd_chart.pivot_table(
                        index="event_time", columns="mini_id", values="drift_score", aggfunc="mean"
                    )
                    st.line_chart(dfd_wide, height=300, use_container_width=True)
                else:
                    st.info("選択されたMiniに対するDriftTrendログがありません。")

            st.divider()

            # Mini別: 選択頻度 vs 平均ドリフト
            st.subheader("📌 Mini選択頻度 × 平均ドリフト量")
            freq = (
                dfp.groupby("selected_mini")["selected_mini"]
                .count()
                .rename("select_count")
                .reset_index()
                .rename(columns={"selected_mini": "mini_id"})
            )
            drift_avg = (
                dfd.groupby("mini_id")["drift_score"]
                .mean()
                .rename("avg_drift")
                .reset_index()
                if "drift_score" in dfd.columns
                else pd.DataFrame(columns=["mini_id", "avg_drift"])
            )
            merged = pd.merge(freq, drift_avg, on="mini_id", how="left")
            if not merged.empty:
                st.dataframe(merged, use_container_width=True)
                st.caption("選択回数が多いMiniほど、意味ドリフトがどのように変化しているかを確認できます。")
            else:
                st.info("結合可能な Commander Policy / DriftTrend データがありません。")
    # Self-Audit機能は現在無効化（SELF_AUDIT_URLが未定義のため）
    # col1, col2 = st.columns([3, 1])
    # with col1:
    #     audit_days = st.slider("解析期間（日数）", 1, 30, 7, 1)
    # with col2:
    #     if st.button("🔄 再解析", type="primary"):
    #         st.rerun()
    # 
    # # Self-Auditを実行
    # SELF_AUDIT_URL = "http://127.0.0.1:8311"  # 必要に応じて定義
    # try:
    #     response = requests.get(
    #         f"{SELF_AUDIT_URL}/self_audit/analyze",
    #         params={"days": audit_days},
    #         timeout=10
    #     )
    #     
    #     if response.status_code == 200:
    #         audit_result = response.json()
    #         
    #         if audit_result.get("status") == "no_data":
    #             st.warning(f"過去{audit_days}日間のReasoningLogが見つかりませんでした。")
    #         else:
    #             scores = audit_result.get("scores", {})
    #             statistics = audit_result.get("statistics", {})
    #             
    #             # スコア表示
    #             st.subheader("📈 自己評価スコア")
    #             
    #             col1, col2, col3, col4, col5 = st.columns(5)
    #             
    #             with col1:
    #                 consistency = scores.get("consistency_score", 0.0)
    #                 st.metric(
    #                     "一貫性スコア",
    #                     f"{consistency:.3f}",
    #                     help="同条件での判断の一貫性（0.0-1.0）"
    #                 )
    #             
    #             with col2:
    #                 drift = scores.get("drift_rate", 0.0)
    #                 st.metric(
    #                     "ドリフト率",
    #                     f"{drift:.3f}",
    #                     delta=f"{-drift:.3f}" if drift > 0 else None,
    #                     help="時系列での判断の変化率（低いほど安定）"
    #                 )
    #             
    #             with col3:
    #                 insight = scores.get("insight_density", 0.0)
    #                 st.metric(
    #                     "インサイト密度",
    #                     f"{insight:.3f}",
    #                     help="思考の深さ・詳細度（0.0-1.0）"
    #                 )
    #             
    #             with col4:
    #                 improvement = scores.get("improvement_trend", 0.0)
    #                 st.metric(
    #                     "改善トレンド",
    #                     f"{improvement:+.3f}",
    #                     delta=f"{improvement:+.3f}" if improvement != 0 else None,
    #                     help="成功率の向上傾向（-1.0-1.0）"
    #                 )
    #             
    #             with col5:
    #                 overall = scores.get("overall_score", 0.0)
    #                 st.metric(
    #                     "総合スコア",
    #                     f"{overall:.3f}",
    #                     help="総合的な思考品質スコア（0.0-1.0）"
    #                 )
    #             
    #             # スコアの詳細説明
    #             with st.expander("📖 スコアの説明", expanded=False):
    #                 st.markdown("""
    #                 - **一貫性スコア**: 同じ条件（Mini+Task）での判断がどれだけ一貫しているか
    #                 - **ドリフト率**: 時系列での判断の変化率（低いほど安定）
    #                 - **インサイト密度**: 思考の深さ（context情報の豊富さ、判断の詳細度）
    #                 - **改善トレンド**: 過去と比較した成功率の向上傾向
    #                 - **総合スコア**: 上記4つのスコアを重み付き平均した総合評価
    #                 """)
    #             
    #             st.divider()
    #             
    #             # 統計情報
    #             st.subheader("📊 詳細統計")
    #             
    #             col1, col2 = st.columns(2)
    #             
    #             with col1:
    #                 st.write("**🧩 Mini別統計**")
    #                 mini_stats = statistics.get("mini_stats", {})
    #                 if mini_stats:
    #                     mini_df = pd.DataFrame([
    #                         {
    #                             "Mini": mini,
    #                             "実行数": stats["count"],
    #                             "成功率": f"{stats['success_rate']*100:.1f}%",
    #                             "インサイト": f"{stats['avg_insight']:.3f}"
    #                         }
    #                         for mini, stats in mini_stats.items()
    #                     ])
    #                     st.dataframe(mini_df, use_container_width=True, hide_index=True)
    #                 else:
    #                     st.info("Mini別統計がありません")
    #             
    #             with col2:
    #                 st.write("**⚙️ タスク別統計**")
    #                 task_stats = statistics.get("task_stats", {})
    #                 if task_stats:
    #                     task_df = pd.DataFrame([
    #                         {
    #                             "タスク": task,
    #                             "実行数": stats["count"],
    #                             "成功率": f"{stats['success_rate']*100:.1f}%",
    #                             "インサイト": f"{stats['avg_insight']:.3f}"
    #                         }
    #                         for task, stats in task_stats.items()
    #                     ])
    #                     st.dataframe(task_df, use_container_width=True, hide_index=True)
    #                 else:
    #                     st.info("タスク別統計がありません")
    #             
    #             # 解析情報
    #             st.caption(f"解析期間: 過去{audit_result.get('period_days', audit_days)}日間 | 総ログ数: {audit_result.get('total_logs', 0)}件 | 解析時刻: {audit_result.get('timestamp', 'N/A')}")
    #     
    #     else:
    #         st.error(f"Self-AuditMiniへの接続に失敗しました（ステータスコード: {response.status_code}）")
    #         st.info("Self-AuditMiniが起動しているか確認してください: `uvicorn no_stall_ai.no_stall.minis.self_audit_mini.service:app --port 8311`")
    # 
    # except requests.exceptions.ConnectionError:
    #     st.warning("Self-AuditMiniに接続できませんでした。")
    #     st.info("Self-AuditMiniを起動してください: `uvicorn no_stall_ai.no_stall.minis.self_audit_mini.service:app --port 8311`")
    # 
    # except Exception as e:
    #     st.error(f"Self-Audit実行中にエラーが発生しました: {e}")


##############################
# タブ4: Evolution Timeline
##############################
with tabs[3]:
    st.subheader("📈 Evolution Timeline")
    st.caption("Commander Policy / Aggregator 状態の時間推移を可視化します。")

    # Commander Policy ログを読み込み
    df_policy_tl = load_commander_policy()

    if df_policy_tl.empty:
        st.info("Commander Policyログがまだありません。`llm_client.py` でLLM呼び出しが行われると表示されます。")
    else:
        # 表示期間（時間）の選択
        col_t1, col_t2 = st.columns(2)
        with col_t1:
            hours_window = st.slider("表示期間（時間）", 1, 48, 6, 1)
        with col_t2:
            mini_filter_tl = st.selectbox(
                "Miniフィルタ（Timeline）",
                ["All"] + sorted(df_policy_tl["mini_name"].dropna().unique())
                if "mini_name" in df_policy_tl.columns
                else ["All"],
            )

        df_tl = df_policy_tl.copy()
        if "event_time" in df_tl.columns:
            now_tl = datetime.now()
            cutoff = now_tl - timedelta(hours=hours_window)
            df_tl = df_tl[df_tl["event_time"] >= cutoff]

        if mini_filter_tl != "All" and "mini_name" in df_tl.columns:
            df_tl = df_tl[df_tl["mini_name"] == mini_filter_tl]

        if df_tl.empty:
            st.info("指定期間・フィルタ内に Commander Policy ログがありません。")
        else:
            st.markdown("#### 時系列：Mini別 成功率 / レイテンシ")

            # 成功率（時間 × Mini）
            if (
                "event_time" in df_tl.columns
                and "mini_name" in df_tl.columns
                and "success" in df_tl.columns
            ):
                df_tl["event_time_floor"] = df_tl["event_time"].dt.floor("H")
                grp = (
                    df_tl.groupby(["event_time_floor", "mini_name"])
                    .agg(
                        success_rate=("success", lambda x: float(sum(x) / len(x))),
                        avg_latency_ms=("latency_ms", "mean"),
                    )
                    .reset_index()
                )

                # 成功率ライン
                success_pivot = grp.pivot_table(
                    index="event_time_floor", columns="mini_name", values="success_rate"
                ).fillna(0.0)
                st.write("**成功率推移（時間 × Mini）**")
                st.line_chart(success_pivot, height=260)

                # レイテンシライン
                latency_pivot = grp.pivot_table(
                    index="event_time_floor", columns="mini_name", values="avg_latency_ms"
                ).fillna(0.0)
                st.write("**平均レイテンシ推移（時間 × Mini）**")
                st.line_chart(latency_pivot, height=260)
            else:
                st.info("成功率/レイテンシの時系列データが不足しています。")

            # --- Transition Heatmap / Sankey View ---
            st.markdown("### 🔥 Transition Heatmap / Sankey View")
            st.caption("経路成功率 × 出現頻度を可視化します（Decay反映済）。")

            try:
                tracker = TransitionTracker()
                df_trans = tracker.to_dataframe()
            except Exception as e:
                df_trans = pd.DataFrame()
                st.warning(f"TransitionTrackerの読み込みに失敗しました: {e}")

            if df_trans.empty:
                st.info("遷移統計データがまだありません。Miniの実行が増えると表示されます。")
            else:
                # 日時型に変換
                if "last_seen" in df_trans.columns:
                    df_trans["last_seen_dt"] = pd.to_datetime(
                        df_trans["last_seen"], errors="coerce"
                    )
                else:
                    df_trans["last_seen_dt"] = pd.NaT

                st.caption("フィルタ設定")
                col_f1, col_f2, col_f3 = st.columns(3)
                with col_f1:
                    min_count = st.slider("最小出現回数", 1, 20, 2, 1)
                with col_f2:
                    sr_min, sr_max = st.slider(
                        "成功率フィルタ", 0.0, 1.0, (0.3, 1.0), 0.05
                    )
                with col_f3:
                    recent_hours = st.slider("直近N時間のみ", 0, 48, 6, 1)

                df_f = df_trans.copy()
                df_f = df_f[df_f["count"] >= min_count]
                df_f = df_f[
                    (df_f["success_rate"] >= sr_min)
                    & (df_f["success_rate"] <= sr_max)
                ]
                if recent_hours > 0 and "last_seen_dt" in df_f.columns:
                    cutoff_ts = datetime.now() - timedelta(hours=recent_hours)
                    df_f = df_f[
                        df_f["last_seen_dt"].notna()
                        & (df_f["last_seen_dt"] >= cutoff_ts)
                    ]

                if df_f.empty:
                    st.info("現在のフィルタ条件に一致する経路はありません。")
                else:
                    # Sankey 用のノード・リンク準備
                    nodes = sorted(set(df_f["src"]) | set(df_f["dst"]))
                    node_index = {n: i for i, n in enumerate(nodes)}

                    sources = [node_index[s] for s in df_f["src"]]
                    targets = [node_index[d] for d in df_f["dst"]]
                    values = df_f["count"].tolist()

                    # 色: 成功率を赤〜緑グラデーションにマップ
                    link_colors = []
                    for sr in df_f["success_rate"]:
                        r = int((1.0 - sr) * 255)
                        g = int(sr * 255)
                        b = 0
                        link_colors.append(f"rgba({r},{g},{b},0.6)")

                    fig = go.Figure(
                        data=[
                            go.Sankey(
                                node=dict(
                                    pad=15,
                                    thickness=15,
                                    label=nodes,
                                    color="#95a5a6",
                                ),
                                link=dict(
                                    source=sources,
                                    target=targets,
                                    value=values,
                                    color=link_colors,
                                    hovertemplate=(
                                        "経路: %{source.label} → %{target.label}<br>"
                                        "回数: %{value}<br>"
                                        "成功率: %{customdata:.2f}"
                                    ),
                                    customdata=df_f["success_rate"].tolist(),
                                ),
                            )
                        ]
                    )
                    fig.update_layout(
                        title_text="Mini Transition Sankey Diagram",
                        font=dict(size=12),
                    )
                    st.plotly_chart(fig, use_container_width=True, height=500)

            st.divider()

            # --- Route Avoidance Log 可視化 ---
            st.markdown("### ⚠️ Route Avoidance Log")
            st.caption("低成功率の危険経路を自動検出した履歴を表示します。")

            df_avoid = load_route_avoidance_logs(
                path=BASE / "no_stall_ai" / "no_stall" / "logs" / "commander.log",
                hours=24,
            )

            if df_avoid.empty:
                st.info("直近24時間の RouteAvoidance ログはありません。")
            else:
                # 集計
                df_avoid["timestamp"] = pd.to_datetime(df_avoid["timestamp"])
                df_avoid["hour"] = df_avoid["timestamp"].dt.floor("H")

                # 経路ごとのブロック統計
                df_route = (
                    df_avoid.groupby(["src", "dst"])
                    .agg(
                        block_count=("timestamp", "count"),
                        last_blocked=("timestamp", "max"),
                        avg_success_rate=("success_rate", "mean"),
                    )
                    .reset_index()
                )

                col_a1, col_a2 = st.columns(2)

                with col_a1:
                    st.markdown("#### 危険経路ランキング")
                    df_route_sorted = df_route.sort_values(
                        ["block_count", "avg_success_rate"],
                        ascending=[False, True],
                    )
                    st.dataframe(
                        df_route_sorted,
                        use_container_width=True,
                        hide_index=True,
                    )

                with col_a2:
                    st.markdown("#### 時系列の回避発火数")
                    df_time = (
                        df_avoid.groupby("hour")["timestamp"]
                        .count()
                        .rename("blocks")
                        .reset_index()
                    )
                    df_time = df_time.set_index("hour")
                    st.line_chart(df_time, height=250)

                # Recovery 状態の可視化（TransitionTrackerに基づく）
                st.markdown("#### 🕊 Route Recovery 状態")
                tracker_for_view = TransitionTracker()
                df_trans_all = tracker_for_view.to_dataframe()
                if "last_seen" in df_trans_all.columns:
                    df_trans_all["last_seen_dt"] = pd.to_datetime(
                        df_trans_all["last_seen"], errors="coerce"
                    )
                else:
                    df_trans_all["last_seen_dt"] = pd.NaT

                # 現在ブロック中の経路
                blocked_rows = []
                now_rr = datetime.now()
                for key, rec in tracker_for_view.data.items():  # type: ignore[attr-defined]
                    blocked_until_str = rec.get("blocked_until")
                    if not blocked_until_str:
                        continue
                    try:
                        t_block = datetime.fromisoformat(blocked_until_str)
                    except Exception:
                        continue
                    if now_rr < t_block:
                        try:
                            src, dst = key.split("->", 1)
                        except ValueError:
                            continue
                        remaining_h = (t_block - now_rr).total_seconds() / 3600.0
                        sr = tracker_for_view.get_success_rate(src, dst)
                        blocked_rows.append(
                            {
                                "src": src,
                                "dst": dst,
                                "success_rate": sr,
                                "blocked_until": t_block,
                                "remaining_hours": round(remaining_h, 2),
                            }
                        )

                col_r1, col_r2 = st.columns(2)
                with col_r1:
                    st.write("**現在ブロック中の経路**")
                    if not blocked_rows:
                        st.info("現在ブロック中の経路はありません。")
                    else:
                        df_blocked = pd.DataFrame(blocked_rows)
                        df_blocked = df_blocked.sort_values(
                            ["remaining_hours", "success_rate"]
                        )
                        st.dataframe(df_blocked, use_container_width=True, hide_index=True)

                with col_r2:
                    st.write("**最近解除された可能性のある経路（last_seen が新しいもの）**")
                    if df_trans_all.empty:
                        st.info("遷移統計がまだありません。")
                    else:
                        # last_seen が新しく、blocked_until が空 or 過去のものを候補とする
                        recent_cut = datetime.now() - timedelta(hours=24)
                        cand = []
                        for key, rec in tracker_for_view.data.items():  # type: ignore[attr-defined]
                            ls = rec.get("last_seen")
                            if not ls:
                                continue
                            try:
                                t_ls = datetime.fromisoformat(ls)
                            except Exception:
                                continue
                            if t_ls < recent_cut:
                                continue
                            blocked_until_str = rec.get("blocked_until")
                            if blocked_until_str:
                                try:
                                    t_block = datetime.fromisoformat(blocked_until_str)
                                    if t_block > datetime.now():
                                        continue  # まだブロック中
                                except Exception:
                                    pass
                            try:
                                src, dst = key.split("->", 1)
                            except ValueError:
                                continue
                            sr = tracker_for_view.get_success_rate(src, dst)
                            cand.append(
                                {
                                    "src": src,
                                    "dst": dst,
                                    "success_rate": sr,
                                    "last_seen": t_ls,
                                }
                            )

                        if not cand:
                            st.info("最近解除された経路はまだ検出されていません。")
                        else:
                            df_recov = pd.DataFrame(cand)
                            df_recov = df_recov.sort_values(
                                ["last_seen", "success_rate"], ascending=[False, False]
                            )
                            st.dataframe(df_recov, use_container_width=True, hide_index=True)

    st.divider()

    # Aggregator / TimePolicy の最新スコア可視化
    st.markdown("#### Aggregator / TimePolicy 状態スナップショット")

    try:
        time_policy = TimeAwarePolicy()
        time_policy.refresh(force=True)
        mini_scores = time_policy._mini_scores  # 内部スコア（0.0〜1.0）
        agg_state = time_policy._load_aggregator_state()
    except Exception as e:
        mini_scores = {}
        agg_state = {}
        st.warning(f"TimePolicyの読み込みに失敗しました: {e}")

    if not agg_state or "mini_metrics" not in agg_state:
        st.info("AggregatorMiniの状態がまだありません。Miniが実行されると表示されます。")
    else:
        metrics = agg_state.get("mini_metrics", {})
        if not metrics:
            st.info("AggregatorMiniのメトリクスがまだありません。")
        else:
            rows = []
            for mini_name, m in metrics.items():
                rows.append(
                    {
                        "Mini": mini_name,
                        "TrustScore": float(m.get("trust_score", 0.0)),
                        "SuccessRate": float(m.get("success_rate", 0.0)),
                        "AvgLatencyMs": float(m.get("avg_latency_ms", 0.0)),
                        "TotalCalls": int(m.get("total_calls", 0)),
                        "TimeAwareScore": float(mini_scores.get(mini_name, 0.5)),
                    }
                )

            df_state = pd.DataFrame(rows)
            df_state = df_state.sort_values("TimeAwareScore", ascending=False)

            col_s1, col_s2 = st.columns([2, 1])
            with col_s1:
                st.write("**Mini別 状態サマリー（最新）**")
                st.dataframe(df_state, use_container_width=True, hide_index=True)
            with col_s2:
                st.write("**TimeAwareScore バー**")
                st.bar_chart(
                    df_state.set_index("Mini")["TimeAwareScore"],
                    height=260,
                    use_container_width=True,
                )

    # 自動更新
    auto_refresh_flag = st.session_state.get("evo_auto_refresh", False)
    refresh_sec = st.session_state.get("evo_refresh_interval", 15)

    if auto_refresh_flag:
        st.caption(f"🔄 Auto refresh 有効中（{refresh_sec} 秒ごと）")
        # 過度な負荷を避けるため、最低5秒以上
        sleep_sec = max(5, int(refresh_sec))
        time.sleep(sleep_sec)
        st.experimental_rerun()

