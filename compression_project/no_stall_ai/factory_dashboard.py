"""
factory_dashboard.py
Factory Layer リアルタイムダッシュボード

Streamlitを使用してFactory Layerの経営数値を可視化
"""
import streamlit as st
import requests
import json
from datetime import datetime, timezone
from typing import Dict, Any, Optional
import time
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import sys
from pathlib import Path

# nostall-cursor のパスを追加（創造曲線統合用）
NOSTALL_CURSOR_PATH = Path(__file__).parent / "nostall-cursor"
if NOSTALL_CURSOR_PATH.exists():
    sys.path.insert(0, str(NOSTALL_CURSOR_PATH))

# ページ設定
st.set_page_config(
    page_title="NoStall Factory Dashboard",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Commander APIのURL（環境変数から取得、デフォルトは127.0.0.1:8200）
COMMANDER_API_URL = st.sidebar.text_input(
    "Commander API URL",
    value="http://127.0.0.1:8200",
    help="NoStall Commander APIのURL（デフォルト: http://127.0.0.1:8200）"
)

# 自動更新間隔（秒）
AUTO_REFRESH_INTERVAL = st.sidebar.slider(
    "自動更新間隔（秒）",
    min_value=5,
    max_value=300,
    value=30,
    step=5
)

# 自動更新の有効/無効
AUTO_REFRESH = st.sidebar.checkbox("自動更新を有効化", value=True)


@st.cache_data(ttl=5)
def fetch_dashboard_data() -> Optional[Dict[str, Any]]:
    """
    ダッシュボードデータを取得
    
    Returns
    -------
    Optional[Dict[str, Any]]
        ダッシュボードデータ
    """
    try:
        response = requests.get(
            f"{COMMANDER_API_URL}/api/factory/dashboard",
            timeout=5
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        st.error(f"データ取得エラー: {e}")
        return None


@st.cache_data(ttl=5)
def fetch_weekly_report() -> Optional[Dict[str, Any]]:
    """
    週次レポートを取得
    
    Returns
    -------
    Optional[Dict[str, Any]]
        週次レポートデータ
    """
    try:
        response = requests.post(
            f"{COMMANDER_API_URL}/api/factory/weekly-report",
            json={"send_notification": False},
            timeout=10
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return None


def format_currency(amount: float) -> str:
    """通貨形式でフォーマット"""
    if amount is None or amount == 0:
        return "¥0"
    return f"¥{amount:,.0f}"


def main():
    """メイン関数"""
    st.title("⚙️ NoStall Factory Layer ダッシュボード")
    st.markdown("---")
    
    # データ取得
    dashboard_data = fetch_dashboard_data()
    
    if dashboard_data is None or dashboard_data.get("status") != "ok":
        st.error("ダッシュボードデータを取得できませんでした。")
        st.info("Commander APIが起動しているか確認してください。")
        return
    
    # 統計情報
    statistics = dashboard_data.get("statistics", {})
    minis_status = dashboard_data.get("minis_status", {})
    recent_history = dashboard_data.get("recent_history", [])
    reports = dashboard_data.get("reports", {})
    
    # メトリクス表示
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            "総操作数",
            statistics.get("total_operations", 0),
            delta=None
        )
    
    with col2:
        success_rate = statistics.get("success_rate", 0)
        st.metric(
            "成功率",
            f"{success_rate:.1f}%",
            delta=None
        )
    
    with col3:
        successful = statistics.get("successful_operations", 0)
        failed = statistics.get("failed_operations", 0)
        st.metric(
            "成功/失敗",
            f"{successful}/{failed}",
            delta=None
        )
    
    with col4:
        avg_time = statistics.get("average_execution_time_ms", 0)
        st.metric(
            "平均実行時間",
            f"{avg_time:.0f}ms",
            delta=None
        )
    
    st.markdown("---")
    
    # 操作タイプ別の統計（データがある場合のみ表示）
    ops_by_type = statistics.get("operations_by_type", {})
    if ops_by_type:
        st.subheader("📊 操作タイプ別統計")
        col1, col2 = st.columns(2)
        
        with col1:
            df_ops = pd.DataFrame([
                {"操作タイプ": k, "回数": v}
                for k, v in ops_by_type.items()
            ])
            fig_bar = px.bar(
                df_ops,
                x="操作タイプ",
                y="回数",
                title="操作タイプ別実行回数",
                color="回数",
                color_continuous_scale="Blues"
            )
            fig_bar.update_layout(showlegend=False, height=300)
            st.plotly_chart(fig_bar, use_container_width=True)
        
        with col2:
            fig_pie = px.pie(
                df_ops,
                values="回数",
                names="操作タイプ",
                title="操作タイプ別割合"
            )
            fig_pie.update_layout(height=300)
            st.plotly_chart(fig_pie, use_container_width=True)
        st.markdown("---")
    
    # Mini状態（データがある場合のみ表示）
    if minis_status:
        st.subheader("🔧 Mini状態")
        minis_df = pd.DataFrame([
            {"Mini": k, "状態": "✅ 利用可能" if v else "❌ 利用不可"}
            for k, v in minis_status.items()
        ])
        st.dataframe(minis_df, use_container_width=True, hide_index=True)
        st.markdown("---")
    
    # 最近の実行履歴（データがある場合のみ表示）
    if recent_history:
        st.subheader("📝 最近の実行履歴")
        history_df = pd.DataFrame(recent_history)
        if not history_df.empty:
            # タイムスタンプをフォーマット
            if "timestamp" in history_df.columns:
                history_df["timestamp"] = pd.to_datetime(history_df["timestamp"]).dt.strftime("%Y-%m-%d %H:%M:%S")
            # 最大10件まで表示
            st.dataframe(history_df.head(10), use_container_width=True, hide_index=True)
        st.markdown("---")
    
    st.markdown("---")
    
    # 週次レポート
    st.subheader("📊 週次経営レポート")
    
    col1, col2 = st.columns([1, 4])
    with col1:
        generate_report = st.button("📈 レポート生成", type="primary", use_container_width=True)
    
    if generate_report:
        with st.spinner("週次レポートを生成中..."):
            report_data = fetch_weekly_report()
            
            if report_data and report_data.get("status") == "ok":
                report = report_data.get("report", {})
                
                # レポート期間を表示
                start_date = report.get("start_date", "")
                end_date = report.get("end_date", "")
                if start_date and end_date:
                    try:
                        start = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
                        end = datetime.fromisoformat(end_date.replace("Z", "+00:00"))
                        st.caption(f"📅 期間: {start.strftime('%Y-%m-%d')} ～ {end.strftime('%Y-%m-%d')}")
                    except:
                        pass
                
                # 操作統計
                ops = report.get("operations", {})
                if ops.get("total", 0) > 0:
                    st.write("**⚙️ 操作統計**")
                    col1, col2, col3 = st.columns(3)
                    col1.metric("総操作数", ops.get("total", 0))
                    col2.metric("成功率", f"{ops.get('success_rate', 0):.1f}%")
                    col3.metric("成功/失敗", f"{ops.get('successful', 0)}/{ops.get('failed', 0)}")
                
                # 売上
                sales = report.get("sales", {})
                if sales.get("total_sales", 0) > 0:
                    st.write("**💰 売上**")
                    col1, col2, col3 = st.columns(3)
                    col1.metric("総売上", format_currency(sales.get("total_sales", 0)))
                    col2.metric("取引数", sales.get("transaction_count", 0))
                    col3.metric("平均単価", format_currency(sales.get("average_amount", 0)))
                
                # 再投資
                reinvestment = report.get("reinvestment", {})
                if reinvestment.get("total_reinvested", 0) > 0:
                    st.write("**🔄 再投資**")
                    col1, col2, col3 = st.columns(3)
                    col1.metric("開発再投資", format_currency(reinvestment.get("reinvest_dev", 0)))
                    col2.metric("貯蓄", format_currency(reinvestment.get("reserve_fund", 0)))
                    col3.metric("実験予算", format_currency(reinvestment.get("experiment_budget", 0)))
                
                # 学習
                learning = report.get("learning", {})
                if learning.get("good_patterns_added", 0) > 0:
                    st.write("**🧠 学習**")
                    st.metric("GoodPattern追加", f"+{learning.get('good_patterns_added', 0)}件")
                
                # データがない場合のメッセージ
                if (ops.get("total", 0) == 0 and sales.get("total_sales", 0) == 0 and 
                    reinvestment.get("total_reinvested", 0) == 0 and learning.get("good_patterns_added", 0) == 0):
                    st.info("📊 レポートは生成されましたが、期間内にデータがありませんでした。")
            else:
                st.error("❌ 週次レポートの生成に失敗しました")
    
    # 創造曲線セクション（統合）
    st.markdown("---")
    try:
        from nostall.minis.creative_stage_mini.factory_dashboard_integration import render_creative_curve_section
        render_creative_curve_section()
    except ImportError as e:
        st.warning(f"創造曲線モジュールの読み込みに失敗しました: {e}")
        st.info("`nostall-cursor` ディレクトリが正しい位置にあるか確認してください。")
    except Exception as e:
        st.error(f"創造曲線の表示中にエラーが発生しました: {e}")
    
    # 自動更新
    if AUTO_REFRESH:
        time.sleep(AUTO_REFRESH_INTERVAL)
        st.rerun()


if __name__ == "__main__":
    main()



