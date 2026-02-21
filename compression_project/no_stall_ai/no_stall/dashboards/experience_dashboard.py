"""
experience_dashboard.py
Experience Dashboard - NoStallの学習と改善の進捗を可視化

ErrorDetectMini × MetaAutoHealOptimizerの統合ビュー
"""
import streamlit as st
import pandas as pd
import json
import glob
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

try:
    import plotly.express as px
    PLOTLY_AVAILABLE = True
except ImportError:
    PLOTLY_AVAILABLE = False
    st.warning("⚠️ plotly not available. Install with: pip install plotly")

# === パス設定 ===
BASE_DIR = Path(__file__).resolve().parents[2]  # no_stall_aiまで
MINI_DIR = BASE_DIR / "no_stall" / "minis" / "error_detect_mini"
REPORT_DIR = BASE_DIR / "no_stall" / "reports" / "auto_heal"
POLICY_FILE = BASE_DIR / "no_stall" / "minis" / "meta_autoheal_optimizer" / "auto_heal_policy.json"

st.set_page_config(page_title="🧠 Experience Dashboard", layout="wide")

st.title("🧠 NoStall Experience Dashboard")
st.caption("学習と改善の進捗を可視化（ErrorDetectMini × MetaAutoHealOptimizer）")

# === データ読込関数 ===
def load_jsonl(path: Path) -> pd.DataFrame:
    """JSONLファイルを読み込んでDataFrameに変換"""
    if not path.exists():
        return pd.DataFrame()
    
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
        data = []
        for line in lines:
            if line.strip():
                try:
                    data.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        return pd.DataFrame(data)
    except Exception as e:
        st.error(f"JSONL読み込みエラー: {e}")
        return pd.DataFrame()


def load_policy() -> Dict[str, Any]:
    """ポリシーファイルを読み込む"""
    if POLICY_FILE.exists():
        try:
            with open(POLICY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            st.warning(f"ポリシー読み込みエラー: {e}")
            return {}
    return {}


def load_weekly_reports(limit: int = 6) -> List[Dict[str, Any]]:
    """週次レポートを読み込む"""
    if not REPORT_DIR.exists():
        return []
    
    try:
        report_files = sorted(
            glob.glob(str(REPORT_DIR / "auto_heal_weekly_*.json")),
            key=lambda x: Path(x).stat().st_mtime,
            reverse=True
        )
        
        reports = []
        for report_path in report_files[:limit]:
            try:
                with open(report_path, "r", encoding="utf-8") as f:
                    reports.append(json.load(f))
            except Exception as e:
                continue
        
        return reports
    except Exception as e:
        st.warning(f"レポート読み込みエラー: {e}")
        return []


# === データ読み込み ===
error_file = MINI_DIR / "error_history.jsonl"
df_errors = load_jsonl(error_file)

reports = load_weekly_reports(limit=6)
policy = load_policy()

# === メインコンテンツ ===

# サマリーメトリクス
st.divider()
st.subheader("📊 サマリーメトリクス")

col1, col2, col3, col4 = st.columns(4)

with col1:
    total_errors = len(df_errors) if not df_errors.empty else 0
    st.metric("総エラー数", total_errors)

with col2:
    if not df_errors.empty and "auto_heal_success" in df_errors.columns:
        attempted = df_errors["auto_heal_attempted"].sum() if "auto_heal_attempted" in df_errors.columns else 0
        successful = df_errors["auto_heal_success"].sum() if attempted > 0 else 0
        success_rate = (successful / attempted * 100) if attempted > 0 else 0
        st.metric("Auto-Heal成功率", f"{success_rate:.1f}%", delta=f"{attempted}回実行")
    else:
        st.metric("Auto-Heal成功率", "N/A")

with col3:
    if reports:
        latest_success_rate = reports[0].get("success_rate", 0)
        st.metric("最新週次成功率", f"{latest_success_rate:.1f}%")
    else:
        st.metric("最新週次成功率", "N/A")

with col4:
    experience_rules = policy.get("experience_rules", [])
    st.metric("学習済みルール数", len(experience_rules))

# === 成功率トレンド ===
st.divider()
st.subheader("📈 Auto-Heal 成功率トレンド")

if reports:
    # レポートデータをDataFrameに変換
    trend_data = []
    for r in reports:
        period = r.get("period", "N/A")
        success_rate = r.get("success_rate", 0)
        total_errors = r.get("total_errors", 0)
        attempts = r.get("auto_heal_attempts", 0)
        
        trend_data.append({
            "期間": period,
            "成功率 (%)": success_rate,
            "総エラー数": total_errors,
            "Auto-Heal実行数": attempts
        })
    
    df_trend = pd.DataFrame(trend_data)
    
    if not df_trend.empty:
        if PLOTLY_AVAILABLE:
            fig = px.line(
                df_trend,
                x="期間",
                y="成功率 (%)",
                markers=True,
                title="Auto-Heal 成功率の推移",
                labels={"成功率 (%)": "成功率 (%)", "期間": "期間"}
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.line_chart(df_trend.set_index("期間")["成功率 (%)"])
        
        # 詳細テーブル
        with st.expander("📋 詳細データ", expanded=False):
            st.dataframe(df_trend, use_container_width=True)
else:
    st.info("まだ週次レポートがありません。レポートが生成されるとここに表示されます。")

# === 学習済みルール ===
st.divider()
st.subheader("🧩 学習済みルール（Experience Rules）")

experience_rules = policy.get("experience_rules", [])

if experience_rules:
    # DataFrameに変換
    rules_data = []
    for rule in experience_rules:
        rules_data.append({
            "パターン": rule.get("pattern", "N/A"),
            "アクション": rule.get("action", "N/A"),
            "優先度": rule.get("priority", "N/A"),
            "説明": rule.get("description", "")[:100],  # 長すぎる場合は切り詰め
            "学習日時": rule.get("learned_at", "N/A")
        })
    
    df_rules = pd.DataFrame(rules_data)
    
    # 優先度でソート
    priority_order = {"high": 3, "medium": 2, "low": 1}
    df_rules["優先度順"] = df_rules["優先度"].map(priority_order).fillna(0)
    df_rules = df_rules.sort_values(["優先度順", "学習日時"], ascending=[False, False])
    df_rules = df_rules.drop(columns=["優先度順"])
    
    st.dataframe(df_rules, use_container_width=True, hide_index=True)
    
    # 優先度別集計
    col1, col2 = st.columns(2)
    with col1:
        priority_counts = df_rules["優先度"].value_counts()
        st.bar_chart(priority_counts)
        st.caption("優先度別ルール数")
    
    with col2:
        if "学習日時" in df_rules.columns:
            # 日付ごとに集計
            df_rules["学習日"] = df_rules["学習日時"].str[:10]  # 日付部分のみ
            daily_counts = df_rules["学習日"].value_counts().sort_index()
            st.bar_chart(daily_counts)
            st.caption("学習日別ルール数")
else:
    st.info("経験学習ルールはまだありません。`/train_experience`を実行すると、失敗事例からルールが生成されます。")

# === 現在のポリシー ===
st.divider()
st.subheader("⚙️ 現在のポリシー（Auto-Heal Policy）")

if policy:
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.json(policy, expanded=False)
    
    with col2:
        st.write("**主要設定値**")
        st.metric("Auto-Heal閾値", f"{policy.get('auto_heal_threshold', 0.7):.2f}")
        st.metric("優先エラー数", len(policy.get("priority_errors", [])))
        st.metric("リトライ回数", policy.get("retry_count", 1))
        
        if "updated_at" in policy:
            st.caption(f"更新日時: {policy['updated_at']}")
        
        if "last_experience_training" in policy:
            st.caption(f"最終経験学習: {policy['last_experience_training']}")
else:
    st.info("ポリシーファイルがまだ生成されていません。`/optimize`を実行するとポリシーが生成されます。")

# === エラー統計 ===
st.divider()
st.subheader("📊 エラー統計（Error Statistics）")

if not df_errors.empty:
    # エラータイプ別統計
    st.write("**エラータイプ別統計**")
    
    if "error_type" in df_errors.columns:
        error_type_counts = df_errors["error_type"].value_counts()
        st.bar_chart(error_type_counts)
        
        with st.expander("📋 エラータイプ詳細", expanded=False):
            error_type_df = pd.DataFrame({
                "エラータイプ": error_type_counts.index,
                "発生回数": error_type_counts.values
            })
            st.dataframe(error_type_df, use_container_width=True, hide_index=True)
    
    # ソース別統計
    st.write("**ソース別統計**")
    
    if "source" in df_errors.columns:
        source_stats = []
        
        for source in df_errors["source"].unique():
            source_df = df_errors[df_errors["source"] == source]
            attempted = source_df["auto_heal_attempted"].sum() if "auto_heal_attempted" in source_df.columns else 0
            successful = source_df["auto_heal_success"].sum() if "auto_heal_success" in source_df.columns else 0
            success_rate = (successful / attempted * 100) if attempted > 0 else 0
            
            source_stats.append({
                "ソース": source,
                "総エラー数": len(source_df),
                "Auto-Heal実行数": attempted,
                "成功数": successful,
                "成功率 (%)": round(success_rate, 1)
            })
        
        df_source_stats = pd.DataFrame(source_stats)
        st.dataframe(df_source_stats, use_container_width=True, hide_index=True)
    
    # 時系列グラフ（最近のエラー）
    st.write("**最近のエラー発生状況**")
    
    if "timestamp" in df_errors.columns:
        df_errors["timestamp"] = pd.to_datetime(df_errors["timestamp"], errors="coerce")
        df_errors_time = df_errors[df_errors["timestamp"].notna()].copy()
        
        if not df_errors_time.empty:
            df_errors_time["日時"] = df_errors_time["timestamp"].dt.strftime("%Y-%m-%d %H:%M")
            df_errors_time["日"] = df_errors_time["timestamp"].dt.date
            
            # 日別集計
            daily_errors = df_errors_time.groupby("日").size()
            st.line_chart(daily_errors)
            st.caption("日別エラー発生数")
else:
    st.info("error_history.jsonl がまだ存在しません。エラーが発生すると自動的に記録されます。")

# === フッター ===
st.divider()
st.caption(f"最終更新: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

