"""
auto_heal_report.py - Auto-Heal Weekly Report Dashboard

週次自己修復レポートを生成・表示するStreamlitダッシュボード
"""
import streamlit as st
from pathlib import Path
import sys
import json
import pandas as pd
from datetime import datetime, timedelta

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[2]  # compression_projectまで
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from no_stall_ai.no_stall.minis.error_detect_mini.report_core import (
    load_error_history,
    generate_weekly_report,
    generate_daily_report
)

st.set_page_config(
    page_title="Auto-Heal Weekly Report",
    page_icon="📈",
    layout="wide"
)

# タブ選択
tab1, tab2 = st.tabs(["📊 レポート生成", "📂 レポートアーカイブ"])

# パス設定
ERROR_HISTORY_PATH = (
    BASE
    / "no_stall_ai"
    / "no_stall"
    / "minis"
    / "error_detect_mini"
    / "error_history.jsonl"
)
REPORTS_DIR = BASE / "no_stall_ai" / "no_stall" / "reports" / "auto_heal"

# ===== サイドバー =====
with st.sidebar:
    st.header("📅 レポート設定")
    
    report_type = st.radio(
        "レポートタイプ",
        ["週次レポート", "日次レポート", "カスタム期間"],
        help="レポートの集計期間を選択"
    )
    
    if report_type == "週次レポート":
        days = st.slider("過去何日分", 1, 30, 7, 1)
        selected_date = None
    elif report_type == "日次レポート":
        selected_date = st.date_input("日付を選択", value=datetime.now())
        days = 1
    else:
        days = st.slider("期間（日数）", 1, 90, 7, 1)
        selected_date = None

# ===== タブ1: レポート生成 =====
with tab1:
    st.title("📈 Auto-Heal Weekly Report")
    st.caption("週次自己修復レポートを生成・表示します。")

    # データ読み込み
    try:
        data = load_error_history(ERROR_HISTORY_PATH)
        
        if not data:
            st.info("まだ error_history.jsonl にデータがありません。ErrorDetectMini にエラーを送ってから再度開いてください。")
        else:
            # レポート生成
            if report_type == "日次レポート":
                report = generate_daily_report(data, selected_date.strftime("%Y-%m-%d") if selected_date else None)
            else:
                report = generate_weekly_report(data, days=days)
            
            # レポート表示
            st.header("📊 サマリー")
            
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric("総エラー数", report["total_errors"])
            
            with col2:
                st.metric("Auto-Heal実行数", report["auto_heal_attempts"])
            
            with col3:
                st.metric("修復成功率", f"{report['success_rate']:.1f}%")
            
            with col4:
                st.metric("平均修復時間", f"{report['avg_time']:.2f} 秒")
            
            st.caption(f"期間: {report['period']}")
            
            st.divider()
            
            # エラータイプ別統計
            st.subheader("📊 頻出エラーTOP5")
            
            if report["top_errors"]:
                for i, (err_type, count) in enumerate(report["top_errors"], 1):
                    percentage = (count / report["total_errors"] * 100) if report["total_errors"] > 0 else 0
                    st.write(f"**{i}. {err_type}**: {count}回 ({percentage:.1f}%)")
                
                # 棒グラフ
                error_df = pd.DataFrame(report["top_errors"], columns=["エラータイプ", "発生回数"])
                st.bar_chart(error_df.set_index("エラータイプ")["発生回数"], height=200)
            else:
                st.info("エラーが発生していません。")
            
            st.divider()
            
            # ソース別統計
            if report.get("sources"):
                st.subheader("🔍 ソース別エラー発生数")
                sources_df = pd.DataFrame(
                    list(report["sources"].items()),
                    columns=["ソース", "発生回数"]
                )
                st.bar_chart(sources_df.set_index("ソース")["発生回数"], height=200)
            
            st.divider()
            
            # ClarifyMini要約
            st.subheader("🧠 ClarifyMini 要約（最近5件）")
            
            if report["summaries"]:
                for i, summary in enumerate(reversed(report["summaries"]), 1):
                    with st.expander(f"要約 #{i}", expanded=(i == len(report["summaries"]))):
                        st.info(summary)
                
                st.caption(f"総要約数: {report.get('total_summaries', len(report['summaries']))}件")
            else:
                st.info("ClarifyMiniによる要約がまだありません。")
            
            st.divider()
            
            # 詳細統計
            st.subheader("📈 詳細統計")
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.write("**エラータイプ別内訳**")
                if report.get("error_types"):
                    for err_type, count in sorted(report["error_types"].items(), key=lambda x: x[1], reverse=True):
                        st.write(f"- {err_type}: {count}回")
                else:
                    st.info("データがありません")
            
            with col2:
                st.write("**ソース別内訳**")
                if report.get("sources"):
                    for source, count in sorted(report["sources"].items(), key=lambda x: x[1], reverse=True):
                        st.write(f"- {source}: {count}回")
                else:
                    st.info("データがありません")
            
            # エクスポート機能
            st.divider()
            st.subheader("💾 レポートエクスポート")
            
            report_json = json.dumps(report, ensure_ascii=False, indent=2, default=str)
            
            col1, col2 = st.columns(2)
            with col1:
                st.download_button(
                    label="📥 JSON形式でダウンロード",
                    data=report_json,
                    file_name=f"auto_heal_report_{datetime.now().strftime('%Y%m%d')}.json",
                    mime="application/json",
                    type="primary"
                )
            with col2:
                if st.button("💾 レポートを保存", type="secondary"):
                    try:
                        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
                        filename = f"auto_heal_manual_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                        filepath = REPORTS_DIR / filename
                        with open(filepath, "w", encoding="utf-8") as f:
                            f.write(report_json)
                        st.success(f"レポートを保存しました: {filepath}")
                        st.rerun()
                    except Exception as e:
                        st.error(f"保存に失敗しました: {e}")
    
    except FileNotFoundError:
        st.error(f"エラー履歴ファイルが見つかりません: {ERROR_HISTORY_PATH}")
        st.info("ErrorDetectMiniが起動し、エラーが記録されるまでお待ちください。")
    
    except Exception as e:
        st.error(f"レポート生成中にエラーが発生しました: {e}")
        st.exception(e)

# ===== タブ2: レポートアーカイブ =====
with tab2:
    st.title("📂 Auto-Heal Reports Archive")
    st.caption("過去に生成されたレポートを一覧表示・比較します。")
    
    # レポートファイル一覧を取得
    if not REPORTS_DIR.exists():
        st.info("レポートディレクトリがまだ作成されていません。レポートを生成するとここに表示されます。")
    else:
        report_files = sorted(REPORTS_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        
        if not report_files:
            st.info("まだレポートが生成されていません。")
        else:
            st.write(f"**保存済みレポート数**: {len(report_files)}件")
            
            # レポート選択
            selected_file = st.selectbox(
                "レポートを選択",
                options=report_files,
                format_func=lambda p: f"{p.name} ({datetime.fromtimestamp(p.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S')})"
            )
            
            if selected_file:
                try:
                    with open(selected_file, "r", encoding="utf-8") as f:
                        saved_report = json.load(f)
                    
                    st.divider()
                    st.subheader("📊 保存されたレポート内容")
                    
                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        st.metric("総エラー数", saved_report.get("total_errors", 0))
                    with col2:
                        st.metric("Auto-Heal実行数", saved_report.get("auto_heal_attempts", 0))
                    with col3:
                        st.metric("修復成功率", f"{saved_report.get('success_rate', 0):.1f}%")
                    with col4:
                        st.metric("平均修復時間", f"{saved_report.get('avg_time', 0):.2f} 秒")
                    
                    st.caption(f"期間: {saved_report.get('period', 'N/A')}")
                    
                    # 頻出エラー
                    if saved_report.get("top_errors"):
                        st.subheader("📊 頻出エラーTOP5")
                        for i, (err_type, count) in enumerate(saved_report["top_errors"], 1):
                            st.write(f"**{i}. {err_type}**: {count}回")
                    
                    # 月次比較（複数レポートがある場合）
                    if len(report_files) > 1:
                        st.divider()
                        st.subheader("📈 月次比較")
                        
                        # 週次レポートのみを抽出
                        weekly_reports = []
                        for rf in report_files[:10]:  # 最新10件まで
                            try:
                                with open(rf, "r", encoding="utf-8") as f:
                                    rp = json.load(f)
                                    if "weekly" in rf.name or rp.get("period_days", 0) == 7:
                                        weekly_reports.append({
                                            "date": rf.name,
                                            "total_errors": rp.get("total_errors", 0),
                                            "success_rate": rp.get("success_rate", 0),
                                            "avg_time": rp.get("avg_time", 0)
                                        })
                            except Exception:
                                continue
                        
                        if weekly_reports:
                            comparison_df = pd.DataFrame(weekly_reports)
                            st.line_chart(comparison_df.set_index("date")[["total_errors", "success_rate"]], height=300)
                    
                    # ダウンロード
                    st.divider()
                    with open(selected_file, "r", encoding="utf-8") as f:
                        report_content = f.read()
                    st.download_button(
                        label="📥 このレポートをダウンロード",
                        data=report_content,
                        file_name=selected_file.name,
                        mime="application/json"
                    )
                    
                except Exception as e:
                    st.error(f"レポート読み込みエラー: {e}")
                    st.exception(e)
