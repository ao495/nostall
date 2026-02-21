"""
view_factory_summary.py
Factory Summary Viewer - Meta-Heal v1.0 可視化ツール

StreamlitベースのFactory Summary可視化ダッシュボード
"""
import streamlit as st
import json
import glob
from pathlib import Path
from datetime import datetime
import sys
import os
try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False
try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False
try:
    import plotly.graph_objects as go
    import plotly.express as px
    from plotly.subplots import make_subplots
    PLOTLY_AVAILABLE = True
except ImportError:
    PLOTLY_AVAILABLE = False

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

# ページ設定
st.set_page_config(
    page_title="NoStall Factory Summary - Meta-Heal v1.0",
    page_icon="🏭",
    layout="wide",
    initial_sidebar_state="expanded"
)

def load_factory_summary():
    """Factory Summary JSONを読み込む"""
    summary_path = BASE / "docs" / "factory_summary_meta_heal.json"
    if summary_path.exists():
        with open(summary_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None

def main():
    """メイン関数"""
    st.title("🏭 NoStall Factory Summary")
    st.subheader("Meta-Heal v1.0 Stable Release")
    
    # Factory Summaryを読み込み
    summary = load_factory_summary()
    if not summary:
        st.error("Factory Summaryが見つかりません: docs/factory_summary_meta_heal.json")
        return
    
    # サイドバー
    with st.sidebar:
        st.header("📊 ナビゲーション")
        page = st.radio(
            "表示ページ",
            ["概要", "統計", "コンポーネント", "マイルストーン", "API", "再現手順", "リアルタイム量産", "バッチ量産", "Adaptive Optimization"]
        )
        
        # 自動更新設定
        st.divider()
        auto_refresh = st.checkbox("🔄 自動更新", value=False)
        if auto_refresh:
            refresh_interval = st.slider("更新間隔（秒）", 1, 60, 5)
        
        st.divider()
        st.info(f"**バージョン**: {summary.get('version', 'N/A')}  \n"
                f"**リリース日**: {summary.get('release_date', 'N/A')}  \n"
                f"**ステータス**: {summary.get('status', 'N/A')}")
        
        # 探索モード切替（API利用可能な場合）
        if REQUESTS_AVAILABLE:
            st.divider()
            st.subheader("🧠 探索モード切替")
            try:
                api_base_env = os.getenv("COMMANDER_API_BASE", "http://127.0.0.1:8010")
                mode_resp = requests.get(f"{api_base_env}/api/factory/exploration-mode/status", timeout=2)
                if mode_resp.status_code == 200:
                    mode_data = mode_resp.json()
                    if mode_data.get("status") == "ok":
                        current_mode = mode_data.get("current_mode", "safe")
                        
                        selected_mode = st.selectbox(
                            "モード選択",
                            ["safe", "aggressive", "hybrid"],
                            index=["safe", "aggressive", "hybrid"].index(current_mode) if current_mode in ["safe", "aggressive", "hybrid"] else 0
                        )
                        
                        if selected_mode != current_mode:
                            if st.button(f"🔀 {selected_mode.upper()} モードに切替"):
                                try:
                                    api_base_env = os.getenv("COMMANDER_API_BASE", "http://127.0.0.1:8010")
                                    resp = requests.post(
                                        f"{api_base_env}/api/factory/exploration-mode/set",
                                        params={"mode": selected_mode, "apply_immediately": "true"},
                                        timeout=5
                                    )
                                    if resp.status_code == 200:
                                        st.success(f"✅ {selected_mode.upper()} モードに切替完了")
                                        st.rerun()
                                    else:
                                        st.error(f"❌ 切替失敗: {resp.status_code}")
                                except Exception as e:
                                    st.error(f"❌ エラー: {e}")
                else:
                    st.info("💡 Commander APIに接続できません")
            except Exception:
                st.info("💡 Commander APIに接続できません")
    
    # 自動更新処理
    if auto_refresh:
        import time
        time.sleep(refresh_interval)
        st.rerun()
    
    # ページ表示
    if page == "概要":
        show_overview(summary)
    elif page == "統計":
        show_statistics(summary)
    elif page == "コンポーネント":
        show_components(summary)
    elif page == "マイルストーン":
        show_milestones(summary)
    elif page == "API":
        show_api_endpoints(summary)
    elif page == "再現手順":
        show_reproduction(summary)
    elif page == "リアルタイム量産":
        show_realtime_production(summary)
    elif page == "バッチ量産":
        show_batch_production(summary)
    elif page == "Adaptive Optimization":
        show_adaptive_optimization()

def show_overview(summary):
    """概要ページ"""
    st.header("🎉 達成事項")
    
    achievement = summary.get("achievement", "")
    description = summary.get("description", "")
    
    st.success(f"**{achievement}**")
    st.info(f"**{description}**")
    
    # 最終統計をカード表示
    stats = summary.get("final_statistics", {})
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            "成功率",
            f"{stats.get('success_rate', 0) * 100:.1f}%",
            delta="100%"
        )
    
    with col2:
        st.metric(
            "失敗数",
            stats.get("failed", 0),
            delta="0",
            delta_color="inverse"
        )
    
    with col3:
        st.metric(
            "総テスト数",
            stats.get("total_tests", 0),
            delta=f"{stats.get('passed', 0)} passed"
        )
    
    with col4:
        status = stats.get("overall_status", "unknown")
        status_emoji = "✅" if status == "healthy" else "⚠️"
        st.metric(
            "状態",
            f"{status_emoji} {status}",
            delta="stable"
        )
    
    st.divider()
    
    # 環境ノイズ処理
    st.subheader("🛡️ 環境ノイズ処理")
    noise_handling = summary.get("environment_noise_handling", {})
    absorption_rate = noise_handling.get("absorption_rate", "0%")
    
    st.success(f"**吸収率: {absorption_rate}**")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.write("**UnicodeEncodeError**")
        unicode_info = noise_handling.get("unicode_encode_error", {})
        st.write(f"- 検出: {unicode_info.get('detection', 'N/A')}")
        st.write(f"- アクション: {unicode_info.get('action', 'N/A')}")
        st.write(f"- ステータス: {unicode_info.get('status', 'N/A')}")
    
    with col2:
        st.write("**Timeout Error**")
        timeout_info = noise_handling.get("timeout_error", {})
        st.write(f"- 検出: {timeout_info.get('detection', 'N/A')}")
        st.write(f"- アクション: {timeout_info.get('action', 'N/A')}")
        st.write(f"- ステータス: {timeout_info.get('status', 'N/A')}")

def show_statistics(summary):
    """統計ページ"""
    st.header("📊 最終統計")
    
    stats = summary.get("final_statistics", {})
    
    # メトリクス表示
    col1, col2 = st.columns(2)
    
    with col1:
        st.metric("成功率", f"{stats.get('success_rate', 0) * 100:.1f}%")
        st.metric("総テスト数", stats.get("total_tests", 0))
        st.metric("通過数", stats.get("passed", 0))
    
    with col2:
        st.metric("失敗数", stats.get("failed", 0))
        st.metric("ELO変化", stats.get("elo_delta", 0.0))
        st.metric("状態", stats.get("overall_status", "unknown"))
    
    st.divider()
    
    # テストカバレッジ
    st.subheader("🧪 テストカバレッジ")
    test_coverage = summary.get("test_coverage", {})
    
    st.write(f"**総スクリプト数**: {test_coverage.get('total_scripts', 0)}")
    st.write(f"**成功率**: {test_coverage.get('success_rate', 0) * 100:.1f}%")
    st.write(f"**環境ノイズ処理**: {test_coverage.get('environment_noise_handled', 0)}件")
    
    st.write("**テストスクリプト一覧**:")
    test_scripts = test_coverage.get("test_scripts", [])
    for i, script in enumerate(test_scripts, 1):
        st.write(f"{i}. `{script}` ✅")

def show_components(summary):
    """コンポーネントページ"""
    st.header("🧩 Factory Components")
    
    components = summary.get("factory_components", {})
    
    for comp_name, comp_info in components.items():
        with st.expander(f"**{comp_name}** - {comp_info.get('status', 'unknown')}"):
            st.write("**機能**:")
            features = comp_info.get("features", [])
            for feature in features:
                st.write(f"- {feature}")
            
            patches = comp_info.get("patches_applied", [])
            if patches:
                st.write("**適用パッチ**:")
                for patch in patches:
                    st.write(f"- {patch}")
            
            init_info = comp_info.get("initialization", {})
            if init_info:
                st.write("**初期化設定**:")
                for key, value in init_info.items():
                    st.write(f"- `{key}`: {value}")

def show_milestones(summary):
    """マイルストーンページ"""
    st.header("📈 マイルストーン")
    
    milestones = summary.get("milestones", [])
    
    # マイルストーンをタイムライン形式で表示
    for milestone in milestones:
        if isinstance(milestone, dict):
            phase = milestone.get("phase", 0)
            name = milestone.get("name", "")
            description = milestone.get("description", "")
            status = milestone.get("status", "unknown")
            
            status_emoji = "✅" if status == "completed" else "⏳"
            
            st.write(f"### {status_emoji} Phase {phase}: {name}")
            st.write(f"**説明**: {description}")
            st.write(f"**ステータス**: {status}")
            st.divider()
        else:
            # 旧形式（文字列）の場合はそのまま表示
            st.write(f"- {milestone} ✅")

def show_api_endpoints(summary):
    """API エンドポイントページ"""
    st.header("🔌 API エンドポイント")
    
    endpoints = summary.get("api_endpoints", {})
    
    for endpoint, info in endpoints.items():
        with st.expander(f"**{info.get('method', 'N/A')} {endpoint}**"):
            st.write(f"**ステータス**: {info.get('status', 'unknown')}")
            st.write(f"**説明**: {info.get('description', 'N/A')}")

def show_reproduction(summary):
    """再現手順ページ"""
    st.header("🔄 再現手順")
    
    repro = summary.get("reproduction_instructions", {})
    
    st.subheader("前提条件")
    prerequisites = repro.get("prerequisites", [])
    for prereq in prerequisites:
        st.write(f"- {prereq}")
    
    st.subheader("実行手順")
    steps = repro.get("steps", [])
    for i, step in enumerate(steps, 1):
        st.write(f"{i}. {step}")
    
    st.subheader("期待結果")
    expected = repro.get("expected_result", {})
    st.json(expected)

def show_realtime_production(summary):
    """リアルタイム量産進行ページ"""
    st.header("⚙️ リアルタイム量産進行")
    
    # Factory Status の読み込み
    factory_status_path = BASE / "logs" / "factory_status.json"
    mini_factory_log_path = BASE / "logs" / "mini_factory_log.jsonl"
    
    # Factory Status 表示
    st.subheader("🏭 Factory Status")
    if factory_status_path.exists():
        try:
            with open(factory_status_path, "r", encoding="utf-8") as f:
                factory_status = json.load(f)
            
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric(
                    "稼働中Mini数",
                    factory_status.get("active_minis", 0),
                    delta=f"総数: {factory_status.get('total_minis', 0)}"
                )
            
            with col2:
                st.metric(
                    "生成済みMini数",
                    factory_status.get("generated_minis", 0),
                    delta=f"今週: {factory_status.get('this_week', 0)}"
                )
            
            with col3:
                st.metric(
                    "平均ELO",
                    f"{factory_status.get('avg_elo', 0.0):.1f}",
                    delta=f"最高: {factory_status.get('max_elo', 0.0):.1f}"
                )
            
            with col4:
                st.metric(
                    "成功率",
                    f"{factory_status.get('success_rate', 0.0) * 100:.1f}%",
                    delta="量産中"
                )
            
            # ELO推移グラフ（サンプルデータ）
            st.write("**ELO推移（直近10件）**")
            elo_history = factory_status.get("elo_history", [])
            if elo_history and PANDAS_AVAILABLE:
                df = pd.DataFrame(elo_history[-10:])
                if "timestamp" in df.columns and "elo" in df.columns:
                    st.line_chart(df.set_index("timestamp")["elo"])
                else:
                    st.info("ELO推移データの形式が不正です")
            elif elo_history:
                st.info("pandasがインストールされていません。ELO推移グラフを表示できません。")
            else:
                st.info("ELO推移データがまだありません")
        
        except Exception as e:
            st.warning(f"Factory Status読み込みエラー: {e}")
            st.info("量産ループがまだ起動していない可能性があります")
    else:
        st.info("Factory Statusファイルが見つかりません。量産ループがまだ起動していない可能性があります。")
    
    st.divider()
    
    # Mini Factory Log 表示
    st.subheader("📝 Mini Factory Log（直近10件）")
    if mini_factory_log_path.exists():
        try:
            log_entries = []
            with open(mini_factory_log_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
                for line in lines[-10:]:  # 直近10件
                    if line.strip():
                        try:
                            log_entries.append(json.loads(line))
                        except:
                            pass
            
            if log_entries:
                for entry in reversed(log_entries):  # 新しい順
                    with st.expander(f"**{entry.get('timestamp', 'N/A')}** - {entry.get('action', 'N/A')}"):
                        st.write(f"**Mini ID**: {entry.get('mini_id', 'N/A')}")
                        st.write(f"**アクション**: {entry.get('action', 'N/A')}")
                        st.write(f"**ステータス**: {entry.get('status', 'N/A')}")
                        if entry.get('elo'):
                            st.write(f"**ELO**: {entry.get('elo', 0.0):.1f}")
                        if entry.get('details'):
                            st.json(entry.get('details', {}))
            else:
                st.info("ログエントリがまだありません")
        
        except Exception as e:
            st.warning(f"Mini Factory Log読み込みエラー: {e}")
    else:
        st.info("Mini Factory Logファイルが見つかりません。量産ループがまだ起動していない可能性があります。")
    
    st.divider()
    
    # 量産ループ状態
    st.subheader("🔄 量産ループ状態")
    
    # Commander APIから状態を取得（オプション）
    if REQUESTS_AVAILABLE:
        try:
            api_base_env = os.getenv("COMMANDER_API_BASE", "http://127.0.0.1:8010")
            response = requests.get(f"{api_base_env}/api/factory/status", timeout=2)
            if response.status_code == 200:
                api_status = response.json()
                st.success("✅ Commander API接続成功")
                st.json(api_status)
            else:
                st.warning("⚠️ Commander APIに接続できません（起動していない可能性があります）")
        except Exception as e:
            st.info(f"💡 Commander APIが起動していない場合、リアルタイムデータは表示されません（エラー: {e})")
    else:
        st.info("💡 requestsライブラリがインストールされていません。Commander API連携は利用できません。")

def show_batch_production(summary):
    """バッチ量産ページ"""
    st.header("⚙️ バッチ量産システム")
    
    # Commander APIからバッチ状態を取得
    if REQUESTS_AVAILABLE:
        try:
            # バッチ状態取得
            api_base_env = os.getenv("COMMANDER_API_BASE", "http://127.0.0.1:8010")
            status_response = requests.get(f"{api_base_env}/api/factory/batch-status", timeout=2)
            if status_response.status_code == 200:
                batch_status = status_response.json()
                
                st.subheader("📊 バッチシステム状態")
                
                col1, col2, col3, col4 = st.columns(4)
                
                with col1:
                    st.metric(
                        "総バッチ数",
                        batch_status.get("total_batches", 0),
                        delta=f"生成数: {batch_status.get('total_generated', 0)}"
                    )
                
                with col2:
                    st.metric(
                        "バッチサイズ",
                        batch_status.get("batch_size", 1),
                        delta=f"間隔: {batch_status.get('interval_seconds', 60)}秒"
                    )
                
                with col3:
                    st.metric(
                        "生成済みMini数",
                        batch_status.get("total_generated", 0),
                        delta="量産中"
                    )
                
                with col4:
                    status = batch_status.get("status", "unknown")
                    st.metric(
                        "ステータス",
                        status,
                        delta="active" if status == "active" else "inactive"
                    )
                
                # 最後のバッチ結果
                last_batch = batch_status.get("last_batch")
                if last_batch:
                    st.subheader("📝 最後のバッチ結果")
                    with st.expander(f"**{last_batch.get('batch_id', 'N/A')}** - {last_batch.get('status', 'N/A')}"):
                        st.write(f"**開始時刻**: {last_batch.get('started_at', 'N/A')}")
                        st.write(f"**完了時刻**: {last_batch.get('completed_at', 'N/A')}")
                        st.write(f"**実行時間**: {last_batch.get('execution_time_ms', 0):.1f}ms")
                        st.write(f"**生成数**: {len(last_batch.get('generated_minis', []))}")
                        st.write(f"**テスト結果数**: {len(last_batch.get('test_results', []))}")
                        st.write(f"**ELO更新数**: {len(last_batch.get('elo_updates', []))}")
                
                # 生成済みMini一覧（直近10件）
                generated_minis = batch_status.get("generated_minis", [])
                if generated_minis:
                    st.subheader("🧩 生成済みMini（直近10件）")
                    for mini in generated_minis:
                        with st.expander(f"**{mini.get('mini_name', 'N/A')}** - {mini.get('status', 'N/A')}"):
                            st.write(f"**タイプ**: {mini.get('mini_type', 'N/A')}")
                            st.write(f"**バージョン**: {mini.get('version', 'N/A')}")
                            st.write(f"**作成日時**: {mini.get('created_at', 'N/A')}")
                            st.write(f"**ELOスコア**: {mini.get('elo_score', 0.0):.1f}")
                            st.write(f"**登録状態**: {mini.get('registration_status', 'N/A')}")
                
                # バッチループ制御
                st.subheader("🔄 バッチループ制御")
                col1, col2 = st.columns(2)
                
                with col1:
                    if st.button("🚀 バッチサイクル実行（1回）"):
                        try:
                            api_base_env = os.getenv("COMMANDER_API_BASE", "http://127.0.0.1:8010")
                            response = requests.post(f"{api_base_env}/api/factory/batch-cycle", timeout=30)
                            if response.status_code == 200:
                                result = response.json()
                                st.success(f"✅ バッチサイクル完了: {result.get('batch_id', 'N/A')}")
                                st.json(result)
                            else:
                                st.error(f"❌ エラー: {response.status_code}")
                        except Exception as e:
                            st.error(f"❌ エラー: {e}")
                
                with col2:
                    max_iterations = st.number_input("最大反復回数", min_value=1, max_value=100, value=5)
                    if st.button("🔄 バッチループ開始"):
                        try:
                            api_base_env = os.getenv("COMMANDER_API_BASE", "http://127.0.0.1:8010")
                            response = requests.post(
                                f"{api_base_env}/api/factory/batch-loop",
                                json={
                                    "max_iterations": max_iterations,
                                    "batch_size": 1,
                                    "interval_seconds": 60.0,
                                    "stop_on_error": False
                                },
                                timeout=5
                            )
                            if response.status_code == 200:
                                st.success("✅ バッチループ開始しました（バックグラウンド実行）")
                            else:
                                st.error(f"❌ エラー: {response.status_code}")
                        except Exception as e:
                            st.error(f"❌ エラー: {e}")
            else:
                st.warning("⚠️ バッチ状態を取得できませんでした")
        except Exception as e:
            st.info(f"💡 Commander APIが起動していない場合、バッチデータは表示されません（エラー: {e})")
    else:
        st.info("💡 requestsライブラリがインストールされていません。Commander API連携は利用できません。")


def get_effective_mode_timeline(mode_history: list, loopheal_timestamps: list) -> dict:
    """
    切替履歴から時刻ごとのeffective_modeマッピングを作成
    
    Parameters
    ----------
    mode_history : list
        探索モード切替履歴（changed_at, mode, previous_modeを含む）
    loopheal_timestamps : list
        LoopHeal実行時刻のリスト
    
    Returns
    -------
    dict
        {timestamp_str: effective_mode} の辞書
    """
    if not mode_history or not loopheal_timestamps:
        return {}
    
    # 切替履歴を時系列でソート
    sorted_history = sorted(
        mode_history,
        key=lambda x: x.get("changed_at", ""),
        reverse=False
    )
    
    # 各LoopHealタイムスタンプに対してeffective_modeを割り当て
    mode_map = {}
    current_mode = None
    
    for lh_ts in loopheal_timestamps:
        # この時点で最も新しい切替を探す
        for switch in sorted_history:
            switch_ts = switch.get("changed_at", "")
            if switch_ts and switch_ts <= lh_ts:
                # Hybridモードの場合はeffective_modeを取得（履歴に含まれていない場合はdefault）
                if switch.get("mode") == "hybrid":
                    # effective_modeは履歴に含まれていない場合、デフォルトでsafe
                    current_mode = switch.get("effective_mode", "safe")
                else:
                    current_mode = switch.get("mode", "safe")
            else:
                break  # 時系列順なので、これ以降は対象外
        
        # 切替履歴がない場合、最初のモードを推測
        if current_mode is None:
            # 最初の切替より前は、最初の切替のprevious_modeを使用
            if sorted_history:
                current_mode = sorted_history[0].get("previous_mode", "safe")
            else:
                current_mode = "safe"
        
        mode_map[lh_ts] = current_mode
    
    return mode_map


def format_switch_reason(switch_reason: dict, target_mode: str) -> str:
    """
    switch_reason を人語1行に変換
    
    Parameters
    ----------
    switch_reason : dict
        switch_reason辞書（detailsキーを含む）
    target_mode : str
        目標モード（"safe" または "aggressive"）
    
    Returns
    -------
    str
        人語化された理由文字列
    """
    if not switch_reason:
        return f"No switch reason recorded. Current effective mode: {target_mode.upper()}"
    
    details = switch_reason.get("details", {})
    if not details:
        # detailsがない場合はraw_reasonを返す
        raw_reason = switch_reason.get("raw_reason", "unknown")
        return f"{raw_reason} → {target_mode.upper()}"
    
    parts = []
    
    # low_success_rate
    if "low_success_rate" in details:
        info = details["low_success_rate"]
        value = round(info.get("value", 0), 2)
        threshold = round(info.get("threshold", 0), 2)
        parts.append(f"low_success_rate ({value} < {threshold})")
    
    # low_stability
    if "low_stability" in details:
        info = details["low_stability"]
        value = round(info.get("value", 0), 2)
        threshold = round(info.get("threshold", 0), 2)
        parts.append(f"low_stability ({value} < {threshold})")
    
    # high_performance
    if "high_performance" in details:
        info = details["high_performance"]
        success = round(info.get("mean_success", 0), 2)
        stability = round(info.get("stability_score", 0), 2)
        factor = round(info.get("stability_factor", 0), 2)
        parts.append(f"high_performance (success={success}, stability={stability}, factor={factor})")
    
    if parts:
        return " + ".join(parts) + f" → {target_mode.upper()}"
    
    # フォールバック
    raw_reason = switch_reason.get("raw_reason", "unknown")
    return f"{raw_reason} → {target_mode.upper()}"


def load_loopheal_history(base_dir: Path, max_files: int = 20) -> list:
    """
    LoopHealログファイルを読み込んで履歴データを返す
    
    Parameters
    ----------
    base_dir : Path
        プロジェクトルートディレクトリ
    max_files : int
        読み込む最大ファイル数（最新N件）
    
    Returns
    -------
    list
        LoopHeal実行履歴のリスト
    """
    log_dir = base_dir / "logs" / "factory_tests"
    if not log_dir.exists():
        return []
    
    # LoopHealログファイルを検索（最新順）
    pattern = str(log_dir / "loop_heal_*.json")
    files = sorted(glob.glob(pattern), reverse=True)[:max_files]
    
    history = []
    for file_path in files:
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                log = json.load(f)
                
                completed_at = log.get("completed_at")
                if not completed_at:
                    continue
                
                # タイムスタンプをdatetimeに変換
                try:
                    dt = datetime.fromisoformat(completed_at.replace("Z", "+00:00"))
                    timestamp = dt.timestamp()
                except:
                    timestamp = 0.0
                
                history.append({
                    "timestamp": timestamp,
                    "completed_at": completed_at,
                    "success_rate": log.get("success_rate", 0.0),
                    "elo_delta": log.get("elo_delta", 0.0),
                    "execution_time_ms": log.get("execution_time_ms", 0.0),
                    "iterations": log.get("iterations", 0),
                    "improvements_applied": log.get("improvements_applied", 0),
                    "overall_status": log.get("overall_status", "unknown"),
                    "file_name": Path(file_path).name
                })
        except Exception as e:
            continue
    
    # タイムスタンプ順にソート（古い順）
    history.sort(key=lambda x: x["timestamp"])
    return history


def show_adaptive_optimization() -> None:
    """Adaptive Optimization ページ（Batch Optimizer の状態表示 + 成長ダッシュボード）"""
    st.header("🧠 Adaptive Optimization & Growth Dashboard (Factory Batch v2)")
    
    if not REQUESTS_AVAILABLE:
        st.info("💡 requestsライブラリがインストールされていません。Commander API連携は利用できません。")
        return
    
    api_base = os.getenv("COMMANDER_API_BASE", "http://127.0.0.1:8010/api/factory")
    
    try:
        resp = requests.get(f"{api_base}/optimizer-status", timeout=5)
        data = resp.json()
    except Exception as e:
        st.error(f"Optimizer status の取得に失敗しました: {e}")
        return
    
    if data.get("status") != "ok":
        st.warning(f"Optimizer not available: {data}")
        return
    
    opt = data.get("optimizer", {}) or {}
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Current Batch Size", opt.get("batch_size", 1))
    with col2:
        st.metric("Current Interval (sec)", f"{opt.get('interval_seconds', 0.0):.1f}")
    with col3:
        st.metric("Mean Success", f"{opt.get('mean_success', 0.0):.2f}")
    with col4:
        st.metric("Stability Factor", f"{opt.get('stability_factor', 0.0):.3f}")
    
    st.divider()
    
    # LoopHeal統合メトリクス
    st.subheader("🔄 LoopHeal (PDCA) 統合メトリクス")
    
    try:
        # 最近のLoopHealジョブ状態を取得（簡易版）
        # 実際には/loop-heal/status/{job_id}で取得する必要があるが、
        # ここではOptimizerに統合されたメトリクスを表示
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Mean ELO Variance", f"{opt.get('mean_elo_variance', 0.0):.4f}")
        with col2:
            history_len = opt.get("history_length", 0)
            st.metric("History Length", history_len)
        with col3:
            elo_var = opt.get("mean_elo_variance", 0.0)
            stability = "🔵 Stable" if elo_var < 0.01 else "🟡 Variable" if elo_var < 0.1 else "🔴 Unstable"
            st.metric("Stability Status", stability)
    except Exception as e:
        st.warning(f"LoopHealメトリクスの取得に失敗: {e}")
    
    st.divider()
    
    # 自律ループモード状態
    st.subheader("🤖 Self-Loop Mode (自律ループ)")
    try:
        scheduler_resp = requests.get(f"{api_base}/scheduler/jobs", timeout=5)
        if scheduler_resp.status_code == 200:
            jobs = scheduler_resp.json().get("jobs", [])
            loop_heal_job = next((j for j in jobs if j.get("id") == "loop_heal_auto"), None)
            
            if loop_heal_job:
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.success("🟢 **自律ループモード: 稼働中**")
                with col2:
                    trigger = loop_heal_job.get("trigger", "")
                    st.text(f"Trigger: {trigger}")
                with col3:
                    next_run = loop_heal_job.get("next_run_time", "N/A")
                    st.text(f"Next Run: {next_run}")
            else:
                st.info("⚪ **自律ループモード: 未稼働** (手動実行のみ)")
        else:
            st.warning("スケジューラー状態を取得できませんでした")
    except Exception as e:
        st.warning(f"スケジューラー状態の取得に失敗: {e}")
    
    st.divider()
    
    # 🧠 探索モード（人格）表示
    st.subheader("🧠 Exploration Mode (探索モード / 人格)")
    
    try:
        mode_resp = requests.get(f"{api_base}/exploration-mode/status", timeout=5)
        if mode_resp.status_code == 200:
            mode_data = mode_resp.json()
            
            if mode_data.get("status") == "ok":
                current_mode = mode_data.get("current_mode", "unknown")
                mode_emoji = {
                    "safe": "🛡️",
                    "aggressive": "⚡",
                    "hybrid": "🤖"
                }.get(current_mode, "❓")
                
                col1, col2, col3, col4 = st.columns(4)
                
                with col1:
                    st.metric(
                        "Current Mode",
                        f"{mode_emoji} {current_mode.upper()}",
                        delta="Active"
                    )
                
                # Hybrid モードの場合は実効モードも表示
                if current_mode == "hybrid":
                    hybrid_info = mode_data.get("hybrid", {})
                    effective_mode = hybrid_info.get("effective_mode", "unknown")
                    effective_emoji = "🛡️" if effective_mode == "safe" else "⚡"
                    
                    with col2:
                        st.metric(
                            "Effective Mode",
                            f"{effective_emoji} {effective_mode.upper()}",
                            delta="Auto"
                        )
                    
                    with col3:
                        last_switch = hybrid_info.get("last_switch_time", "N/A")
                        if last_switch != "N/A":
                            try:
                                from datetime import datetime
                                switch_dt = datetime.fromisoformat(last_switch.replace("Z", "+00:00"))
                                now = datetime.now(switch_dt.tzinfo)
                                elapsed = (now - switch_dt).total_seconds()
                                cooldown = 300  # 5分
                                remaining = max(0, cooldown - elapsed)
                                st.metric(
                                    "Cooldown Remaining",
                                    f"{int(remaining)}s",
                                    delta=f"Last: {switch_dt.strftime('%H:%M:%S')}"
                                )
                            except:
                                st.metric("Last Switch", last_switch)
                        else:
                            st.metric("Last Switch", "Never")
                    
                    with col4:
                        mode_history = mode_data.get("mode_history", [])
                        if mode_history:
                            last_switch_info = mode_history[-1]
                            st.metric(
                                "Switch Count",
                                len(mode_history),
                                delta=f"Latest: {last_switch_info.get('previous_mode', 'N/A')} → {last_switch_info.get('mode', 'N/A')}"
                            )
                        else:
                            st.metric("Switch Count", "0")
                else:
                    # Safe/Aggressive モードの場合はパラメータを表示
                    params = mode_data.get("parameters", {})
                    loop_heal_params = params.get("loop_heal", {})
                    
                    with col2:
                        st.metric(
                            "LoopHeal Interval",
                            f"{loop_heal_params.get('interval_seconds', 0)}s",
                            delta=f"Max Iter: {loop_heal_params.get('max_iterations', 0)}"
                        )
                    
                    with col3:
                        batch_params = params.get("batch_optimizer", {})
                        st.metric(
                            "Learning Rate",
                            f"{batch_params.get('learning_rate', 0):.3f}",
                            delta=f"Explore: {batch_params.get('exploration_rate', 0):.2f}"
                        )
                    
                    with col4:
                        watchdog_params = params.get("watchdog", {})
                        st.metric(
                            "WatchDog Threshold",
                            watchdog_params.get("consecutive_failures_threshold", 0),
                            delta="Failures before recovery"
                        )
                
                # 人格の判断理由（Hybrid モードの場合）
                if current_mode == "hybrid":
                    hybrid_info = mode_data.get("hybrid", {})
                    switch_reason = hybrid_info.get("switch_reason")
                    effective_mode = hybrid_info.get("effective_mode", "unknown")
                    
                    if switch_reason:
                        reason_text = format_switch_reason(switch_reason, effective_mode)
                        st.markdown("### 🗣️ Persona Decision Reason")
                        st.info(f"**Reason**: {reason_text}")
                
                # モード切替履歴（直近5件）
                mode_history = mode_data.get("mode_history", [])
                if mode_history:
                    st.write("**Mode Switch History (直近5件)**")
                    with st.expander("📜 切替履歴を表示"):
                        for entry in mode_history[-5:][::-1]:  # 新しい順
                            mode_name = entry.get("mode", "unknown")
                            prev_mode = entry.get("previous_mode", "unknown")
                            changed_at = entry.get("changed_at", "N/A")
                            effective_mode = entry.get("effective_mode")
                            
                            # Hybrid切替の場合はeffective_modeも表示
                            if mode_name == "hybrid" and effective_mode:
                                st.write(f"**{changed_at}**: {prev_mode} → {mode_name} (effective: {effective_mode})")
                            else:
                                st.write(f"**{changed_at}**: {prev_mode} → {mode_name}")
                            
                            # 切替理由があれば表示
                            reason = entry.get("reason", "")
                            if reason:
                                st.caption(f"  理由: {reason}")
                
                # モード説明
                mode_descriptions = {
                    "safe": "🛡️ **Safe Mode**: 安定性重視。成功率を最優先し、ELO低下を抑制します。",
                    "aggressive": "⚡ **Aggressive Mode**: 成長重視。積極的に探索し、失敗を許容してパフォーマンス向上を狙います。",
                    "hybrid": "🤖 **Hybrid Mode**: 自動切替。状況に応じてSafe/Aggressiveを自動で切り替えます。"
                }
                
                st.info(mode_descriptions.get(current_mode, ""))
            else:
                st.warning(f"探索モード状態取得失敗: {mode_data.get('message', 'Unknown error')}")
        else:
            st.warning("⚠️ 探索モード状態を取得できませんでした")
    except Exception as e:
        st.info(f"💡 探索モード情報の取得に失敗: {e}")
    
    st.divider()
    
    # 📊 人格別パフォーマンスサマリ
    st.subheader("📊 Persona Performance Summary (人格別成績表)")
    
    try:
        if REQUESTS_AVAILABLE:
            perf_resp = requests.get(
                f"{api_base}/exploration-mode/performance-summary",
                params={"limit": 50},
                timeout=5
            )
            if perf_resp.status_code == 200:
                perf_data = perf_resp.json()
                
                if perf_data.get("status") == "ok":
                    safe_summary = perf_data.get("safe", {})
                    aggressive_summary = perf_data.get("aggressive", {})
                    all_summary = perf_data.get("all", {})
                    
                    # サマリをカード形式で表示
                    col1, col2, col3 = st.columns(3)
                    
                    with col1:
                        st.markdown("### 🛡️ SAFE Mode")
                        if safe_summary.get("count", 0) > 0:
                            st.metric(
                                "判断回数",
                                safe_summary.get("count", 0),
                                delta=f"分析対象"
                            )
                            st.metric(
                                "平均成功率",
                                f"{safe_summary.get('avg_success_rate', 0):.1%}",
                                delta=f"{safe_summary.get('avg_success_improvement', 0):.1%}" if safe_summary.get('avg_success_improvement', 0) > 0 else None
                            )
                            st.metric(
                                "平均ELO変動",
                                f"{safe_summary.get('avg_elo_delta', 0):+.2f}",
                                delta=f"合計: {safe_summary.get('total_elo_delta', 0):+.2f}"
                            )
                            st.metric(
                                "健全率",
                                f"{safe_summary.get('healthy_rate', 0):.1%}",
                                delta=f"改善: {safe_summary.get('avg_improvements', 0):.1f}/回"
                            )
                        else:
                            st.info("データ不足")
                    
                    with col2:
                        st.markdown("### ⚡ AGGRESSIVE Mode")
                        if aggressive_summary.get("count", 0) > 0:
                            st.metric(
                                "判断回数",
                                aggressive_summary.get("count", 0),
                                delta=f"分析対象"
                            )
                            st.metric(
                                "平均成功率",
                                f"{aggressive_summary.get('avg_success_rate', 0):.1%}",
                                delta=f"{aggressive_summary.get('avg_success_improvement', 0):.1%}" if aggressive_summary.get('avg_success_improvement', 0) > 0 else None
                            )
                            st.metric(
                                "平均ELO変動",
                                f"{aggressive_summary.get('avg_elo_delta', 0):+.2f}",
                                delta=f"合計: {aggressive_summary.get('total_elo_delta', 0):+.2f}"
                            )
                            st.metric(
                                "健全率",
                                f"{aggressive_summary.get('healthy_rate', 0):.1%}",
                                delta=f"改善: {aggressive_summary.get('avg_improvements', 0):.1f}/回"
                            )
                        else:
                            st.info("データ不足")
                    
                    with col3:
                        st.markdown("### 📈 All Modes")
                        if all_summary.get("count", 0) > 0:
                            st.metric(
                                "総判断回数",
                                all_summary.get("count", 0),
                                delta=f"分析対象"
                            )
                            st.metric(
                                "平均成功率",
                                f"{all_summary.get('avg_success_rate', 0):.1%}",
                                delta=f"{all_summary.get('avg_success_improvement', 0):.1%}" if all_summary.get('avg_success_improvement', 0) > 0 else None
                            )
                            st.metric(
                                "平均ELO変動",
                                f"{all_summary.get('avg_elo_delta', 0):+.2f}",
                                delta=f"合計: {all_summary.get('total_elo_delta', 0):+.2f}"
                            )
                            st.metric(
                                "健全率",
                                f"{all_summary.get('healthy_rate', 0):.1%}",
                                delta=f"改善: {all_summary.get('avg_improvements', 0):.1f}/回"
                            )
                        else:
                            st.info("データ不足")
                    
                    # 比較サマリ
                    if safe_summary.get("count", 0) > 0 and aggressive_summary.get("count", 0) > 0:
                        st.markdown("---")
                        st.markdown("### 🔍 比較分析")
                        
                        comp_col1, comp_col2, comp_col3, comp_col4 = st.columns(4)
                        
                        with comp_col1:
                            safe_sr = safe_summary.get("avg_success_rate", 0)
                            agg_sr = aggressive_summary.get("avg_success_rate", 0)
                            if safe_sr > agg_sr:
                                st.success(f"🛡️ SAFEが{((safe_sr - agg_sr) / agg_sr * 100) if agg_sr > 0 else 0:.1f}%高い成功率")
                            elif agg_sr > safe_sr:
                                st.info(f"⚡ AGGRESSIVEが{((agg_sr - safe_sr) / safe_sr * 100) if safe_sr > 0 else 0:.1f}%高い成功率")
                            else:
                                st.info("成功率は同等")
                        
                        with comp_col2:
                            safe_elo = safe_summary.get("avg_elo_delta", 0)
                            agg_elo = aggressive_summary.get("avg_elo_delta", 0)
                            if agg_elo > safe_elo:
                                st.success(f"⚡ AGGRESSIVEが{agg_elo - safe_elo:.2f}多いELO獲得")
                            elif safe_elo > agg_elo:
                                st.info(f"🛡️ SAFEが{safe_elo - agg_elo:.2f}多いELO獲得")
                            else:
                                st.info("ELO変動は同等")
                        
                        with comp_col3:
                            safe_health = safe_summary.get("healthy_rate", 0)
                            agg_health = aggressive_summary.get("healthy_rate", 0)
                            if safe_health > agg_health:
                                st.success(f"🛡️ SAFEが{((safe_health - agg_health) / agg_health * 100) if agg_health > 0 else 0:.1f}%高い健全率")
                            elif agg_health > safe_health:
                                st.info(f"⚡ AGGRESSIVEが{((agg_health - safe_health) / safe_health * 100) if safe_health > 0 else 0:.1f}%高い健全率")
                            else:
                                st.info("健全率は同等")
                        
                        with comp_col4:
                            safe_imp = safe_summary.get("avg_improvements", 0)
                            agg_imp = aggressive_summary.get("avg_improvements", 0)
                            if agg_imp > safe_imp:
                                st.success(f"⚡ AGGRESSIVEが{agg_imp - safe_imp:.1f}多い改善/回")
                            elif safe_imp > agg_imp:
                                st.info(f"🛡️ SAFEが{safe_imp - agg_imp:.1f}多い改善/回")
                            else:
                                st.info("改善数は同等")
                    
                    # 分析時刻
                    analyzed_at = perf_data.get("analyzed_at", "N/A")
                    if analyzed_at != "N/A":
                        st.caption(f"📅 分析時刻: {analyzed_at}")
                elif perf_data.get("status") == "no_data":
                    st.info(f"💡 パフォーマンスデータがまだありません: {perf_data.get('message', '')}")
                else:
                    error_msg = perf_data.get('message', 'Unknown error')
                    if error_msg == 'Unknown error':
                        st.info("💡 パフォーマンスデータがまだありません（LoopHealを数回実行すると表示されます）")
                    else:
                        st.warning(f"⚠️ パフォーマンスサマリ取得失敗: {error_msg}")
            else:
                st.warning("⚠️ パフォーマンスサマリを取得できませんでした")
        else:
            st.info("💡 requestsライブラリが必要です")
    except Exception as e:
        st.info(f"💡 パフォーマンスサマリの取得に失敗: {e}")
    
    st.divider()
    
    # 🧠 switch_reason別 正答率分析
    st.subheader("🧠 Switch Reason Analysis (判断理由別 正答率分析)")
    
    try:
        if REQUESTS_AVAILABLE:
            reason_resp = requests.get(
                f"{api_base}/exploration-mode/switch-reason-analysis",
                params={"limit": 50},
                timeout=5
            )
            if reason_resp.status_code == 200:
                reason_data = reason_resp.json()
                
                if reason_data.get("status") == "ok":
                    analysis = reason_data.get("analysis", {})
                    total_records = reason_data.get("total_records_analyzed", 0)
                    
                    if analysis:
                        st.info(f"📊 分析対象: {total_records}件の判断 | 分析理由: {len(analysis)}種類")
                        
                        # 理由別にテーブル表示
                        reason_rows = []
                        for reason_key, stats in analysis.items():
                            is_accurate = stats.get("is_accurate", False)
                            accuracy_score = stats.get("accuracy_score", 0.0)
                            accuracy_emoji = "✅" if is_accurate else "⚠️"
                            
                            # 理由の説明
                            reason_desc = {
                                "low_success_rate": "成功率低下検知",
                                "low_stability": "安定性低下検知",
                                "high_performance": "高パフォーマンス検知"
                            }.get(reason_key, reason_key)
                            
                            reason_rows.append({
                                "理由": f"{accuracy_emoji} {reason_desc}",
                                "判断回数": stats.get("count", 0),
                                "精度スコア": f"{accuracy_score:.2f}",
                                "切替後成功率": f"{stats.get('avg_success_rate_after', 0):.1%}",
                                "成功率改善": f"{stats.get('avg_success_improvement', 0):.2%}",
                                "ELO変動": f"{stats.get('avg_elo_delta', 0):+.2f}",
                                "健全率": f"{stats.get('healthy_rate', 0):.1%}",
                                "切替先": str(stats.get("target_mode_distribution", {}))
                            })
                        
                        # DataFrameで表示
                        if PANDAS_AVAILABLE:
                            import pandas as pd
                            df_reasons = pd.DataFrame(reason_rows)
                            st.dataframe(df_reasons, use_container_width=True, hide_index=True)
                        else:
                            # pandasがない場合は表形式で表示
                            for row in reason_rows:
                                st.write(f"**{row['理由']}**")
                                st.write(f"- 判断回数: {row['判断回数']} | 精度スコア: {row['精度スコア']}")
                                st.write(f"- 切替後成功率: {row['切替後成功率']} | 改善: {row['成功率改善']}")
                                st.write(f"- ELO変動: {row['ELO変動']} | 健全率: {row['健全率']}")
                                st.write("---")
                        
                        # インサイト表示
                        st.markdown("### 💡 インサイト")
                        
                        # 最も精度が高い理由
                        if reason_rows:
                            best_reason = reason_rows[0]
                            st.success(
                                f"🎯 **最も当たる判断理由**: {best_reason['理由']} "
                                f"(精度スコア: {best_reason['精度スコア']}, "
                                f"判断回数: {best_reason['判断回数']}回)"
                            )
                        
                        # 精度が低い理由を検出
                        low_accuracy_reasons = [
                            r for r in reason_rows
                            if float(r['精度スコア']) < 0.5 and int(r['判断回数']) >= 2
                        ]
                        if low_accuracy_reasons:
                            st.warning(
                                f"⚠️ **精度が低い判断理由**（再検討推奨）:\n"
                                + "\n".join([
                                    f"- {r['理由']}: 精度スコア {r['精度スコア']} (判断回数: {r['判断回数']})"
                                    for r in low_accuracy_reasons
                                ])
                            )
                        
                        # 分析時刻
                        analyzed_at = reason_data.get("analyzed_at", "N/A")
                        if analyzed_at != "N/A":
                            st.caption(f"📅 分析時刻: {analyzed_at}")
                        
                        # 自動チューニングセクション
                        st.markdown("---")
                        st.markdown("### ⚙️ Auto-Tuning (自動チューニング)")
                        
                        # 現在のチューニング状態を取得
                        try:
                            tuning_status_resp = requests.get(
                                f"{api_base}/exploration-mode/tuning-status",
                                timeout=5
                            )
                            if tuning_status_resp.status_code == 200:
                                tuning_status = tuning_status_resp.json()
                                if tuning_status.get("status") == "ok":
                                    hybrid_thresholds = tuning_status.get("hybrid_thresholds", {})
                                    
                                    col1, col2 = st.columns(2)
                                    
                                    with col1:
                                        st.write("**現在の閾値設定**")
                                        current_threshold = hybrid_thresholds.get('success_rate_threshold', 0.8)
                                        st.metric(
                                            "Success Rate Threshold",
                                            f"{current_threshold:.2f}",
                                            delta="判定基準"
                                        )
                                        
                                        # ガードレール設定の表示
                                        guardrails = tuning_status.get("guardrails", {})
                                        if guardrails:
                                            threshold_guardrail = guardrails.get("success_rate_threshold", {})
                                            if threshold_guardrail:
                                                min_val = threshold_guardrail.get("min", 0.65)
                                                max_val = threshold_guardrail.get("max", 0.90)
                                                within_limits = threshold_guardrail.get("within_limits", True)
                                                
                                                st.info(
                                                    f"🛡️ **ガードレール**: "
                                                    f"範囲 [{min_val:.2f} - {max_val:.2f}] "
                                                    f"{'✅ 範囲内' if within_limits else '⚠️ 範囲外'}"
                                                )
                                        
                                        st.metric(
                                            "Mode Switch Cooldown",
                                            f"{hybrid_thresholds.get('mode_switch_cooldown', 300)}s",
                                            delta="切替間隔"
                                        )
                                    
                                    with col2:
                                        st.write("**自動チューニング実行**")
                                        adjustment_rate = st.slider(
                                            "調整率",
                                            min_value=0.05,
                                            max_value=0.20,
                                            value=0.10,
                                            step=0.05,
                                            help="精度が低い判断理由の閾値を緩和する割合"
                                        )
                                        
                                        if st.button("🔧 自動チューニング実行", type="primary"):
                                            with st.spinner("チューニング中..."):
                                                try:
                                                    tune_resp = requests.post(
                                                        f"{api_base}/exploration-mode/auto-tune",
                                                        params={"adjustment_rate": adjustment_rate},
                                                        timeout=10
                                                    )
                                                    
                                                    if tune_resp.status_code == 200:
                                                        tune_result = tune_resp.json()
                                                        if tune_result.get("status") == "ok":
                                                            applied_count = tune_result.get("applied_count", 0)
                                                            adjustments = tune_result.get("adjustments", [])
                                                            
                                                            if applied_count > 0:
                                                                st.success(f"✅ {applied_count}個の調整を適用しました")
                                                                
                                                                st.write("**適用された調整**")
                                                                for adj in adjustments:
                                                                    if adj.get("adjustment_applied"):
                                                                        guardrail_info = adj.get("guardrail_applied", {})
                                                                        st.write(
                                                                            f"- **{adj['parameter']}**: "
                                                                            f"{adj['old_value']:.3f} → {adj['new_value']:.3f} "
                                                                            f"({adj['reason']})"
                                                                        )
                                                                        if guardrail_info:
                                                                            limits = guardrail_info.get("threshold_limit", {})
                                                                            st.caption(
                                                                                f"  🛡️ ガードレール適用: "
                                                                                f"範囲 [{limits.get('min', 0):.2f} - {limits.get('max', 1):.2f}], "
                                                                                f"最大調整幅: {guardrail_info.get('max_adjustment_limit', 0):.0%}"
                                                                            )
                                                            else:
                                                                # applied_count == 0 の場合
                                                                # ガードレールにより調整がスキップされた場合の表示
                                                                skipped_adjustments = [
                                                                    adj for adj in adjustments
                                                                    if not adj.get("adjustment_applied") and "ガードレール" in adj.get("reason", "")
                                                                ]
                                                                if skipped_adjustments:
                                                                    st.warning("⚠️ ガードレール制限により一部の調整がスキップされました")
                                                                    for adj in skipped_adjustments:
                                                                        st.caption(f"  - {adj.get('reason', '')}")
                                                                else:
                                                                    st.info("💡 調整は適用されませんでした（データ不足または閾値が適切）")
                                                        else:
                                                            tune_msg = tune_result.get('message', 'Unknown error')
                                                            if tune_msg == 'Unknown error':
                                                                st.info("💡 チューニングデータがまだありません（判断理由分析が実行可能になると自動チューニングが有効になります）")
                                                            else:
                                                                st.warning(f"⚠️ チューニング失敗: {tune_msg}")
                                                    else:
                                                        st.error(f"❌ APIエラー: {tune_resp.status_code}")
                                                except Exception as e:
                                                    st.error(f"❌ エラー: {e}")
                        except Exception:
                            pass  # チューニング状態取得失敗は無視
                        
                        # ロールバックチェック
                        st.markdown("---")
                        st.markdown("### 🔄 Rollback Check (ロールバック確認)")
                        st.caption("調整後の悪化を検出して自動で元に戻します（Guardrail③）")
                        
                        if st.button("🔄 ロールバックチェック実行", type="secondary"):
                            with st.spinner("ロールバックチェック中..."):
                                try:
                                    rollback_resp = requests.post(
                                        f"{api_base}/exploration-mode/check-rollback",
                                        timeout=10
                                    )
                                    
                                    if rollback_resp.status_code == 200:
                                        rollback_result = rollback_resp.json()
                                        if rollback_result.get("status") == "ok":
                                            rollback_count = rollback_result.get("rollback_count", 0)
                                            rollbacks = rollback_result.get("rollbacks", [])
                                            
                                            if rollback_count > 0:
                                                st.warning(f"⚠️ {rollback_count}個の調整をロールバックしました")
                                                
                                                st.write("**ロールバックされた調整**")
                                                for rb in rollbacks:
                                                    st.write(
                                                        f"- **{rb['parameter']}**: "
                                                        f"{rb['rolled_back_from']:.3f} → {rb['rolled_back_to']:.3f} "
                                                        f"({rb['reason']})"
                                                    )
                                                    st.caption(
                                                        f"  調整前精度: {rb.get('before_accuracy', 0):.3f} → "
                                                        f"調整後精度: {rb.get('after_accuracy', 0):.3f} "
                                                        f"（評価回数: {rb.get('evaluation_records_count', 0)}回）"
                                                    )
                                                
                                                st.info("💡 ページをリロードして最新の状態を確認してください")
                                            else:
                                                st.success("✅ ロールバック不要（全ての調整が良好です）")
                                        elif rollback_result.get("status") == "no_data":
                                            st.info(f"💡 ロールバック評価データがまだありません: {rollback_result.get('message', '')}")
                                        else:
                                            rollback_msg = rollback_result.get('message', 'Unknown error')
                                            if rollback_msg == 'Unknown error':
                                                st.info("💡 ロールバック評価データがまだありません（自動チューニングが実行されると評価可能になります）")
                                            else:
                                                st.warning(f"⚠️ ロールバックチェック失敗: {rollback_msg}")
                                    else:
                                        st.error(f"❌ APIエラー: {rollback_resp.status_code}")
                                except Exception as e:
                                    st.error(f"❌ エラー: {e}")
                    else:
                        st.info("💡 分析対象の判断理由が見つかりませんでした")
                elif reason_data.get("status") == "no_data":
                    st.info(f"💡 分析データがまだありません: {reason_data.get('message', '')}")
                else:
                    error_msg = reason_data.get('message', 'Unknown error')
                    if error_msg == 'Unknown error':
                        st.info("💡 判断理由分析データがまだありません（LoopHealを数回実行し、metrics_afterが記録されると表示されます）")
                    else:
                        st.warning(f"⚠️ 判断理由分析取得失敗: {error_msg}")
            else:
                st.warning("⚠️ 判断理由分析を取得できませんでした")
        else:
            st.info("💡 requestsライブラリが必要です")
    except Exception as e:
        st.info(f"💡 判断理由分析の取得に失敗: {e}")
    
    st.divider()
    
    # 📈 学習曲線（判断理由の成長）
    st.subheader("📈 Learning Curve (学習曲線) - Switch Reason Evolution")
    
    try:
        if REQUESTS_AVAILABLE:
            curve_resp = requests.get(
                f"{api_base}/exploration-mode/learning-curve",
                timeout=5
            )
            if curve_resp.status_code == 200:
                curve_data = curve_resp.json()
                
                if curve_data.get("status") == "ok":
                    curves = curve_data.get("curves", {})
                    threshold_history = curve_data.get("threshold_history", {})
                    
                    if curves:
                        # Plotlyで学習曲線を表示
                        if PLOTLY_AVAILABLE:
                            # 理由ごとにグラフを作成
                            for reason_key, curve_data_points in curves.items():
                                reason_desc = {
                                    "low_success_rate": "成功率低下検知",
                                    "low_stability": "安定性低下検知",
                                    "high_performance": "高パフォーマンス検知"
                                }.get(reason_key, reason_key)
                                
                                st.markdown(f"### {reason_desc} ({reason_key})")
                                
                                timestamps = curve_data_points.get("timestamps", [])
                                accuracy_scores = curve_data_points.get("accuracy_scores", [])
                                success_rates = curve_data_points.get("success_rates_after", [])
                                improvements = curve_data_points.get("success_improvements", [])
                                
                                if timestamps and len(timestamps) > 0:
                                    import pandas as pd
                                    
                                    # タイムスタンプをdatetimeに変換
                                    try:
                                        df_times = pd.to_datetime(timestamps)
                                    except:
                                        df_times = timestamps
                                    
                                    # サブプロット作成
                                    fig = make_subplots(
                                        rows=2, cols=1,
                                        subplot_titles=("精度スコアの推移", "成功率改善の推移"),
                                        vertical_spacing=0.15,
                                        row_heights=[0.5, 0.5]
                                    )
                                    
                                    # 精度スコア
                                    fig.add_trace(
                                        go.Scatter(
                                            x=df_times,
                                            y=accuracy_scores,
                                            mode="lines+markers",
                                            name="精度スコア",
                                            line=dict(color="#1f77b4", width=2),
                                            marker=dict(size=6)
                                        ),
                                        row=1, col=1
                                    )
                                    
                                    # 成功率改善
                                    fig.add_trace(
                                        go.Scatter(
                                            x=df_times,
                                            y=improvements,
                                            mode="lines+markers",
                                            name="成功率改善",
                                            line=dict(color="#2ca02c", width=2),
                                            marker=dict(size=6)
                                        ),
                                        row=2, col=1
                                    )
                                    
                                    # 閾値調整点をマーカーで表示
                                    if threshold_history:
                                        for param, history_list in threshold_history.items():
                                            if param == "success_rate_threshold" and reason_key == "low_success_rate":
                                                for tuning in history_list:
                                                    if tuning.get("reason_key") == reason_key:
                                                        try:
                                                            tune_time = pd.to_datetime(tuning.get("timestamp", ""))
                                                            new_value = tuning.get("new_value", 0.0)
                                                            
                                                            # 閾値調整点に縦線
                                                            fig.add_vline(
                                                                x=tune_time,
                                                                line_dash="dash",
                                                                line_color="orange",
                                                                opacity=0.7,
                                                                annotation_text=f"閾値調整: {new_value:.2f}",
                                                                annotation_position="top",
                                                                row=1, col=1
                                                            )
                                                        except:
                                                            pass
                                    
                                    fig.update_layout(
                                        height=500,
                                        title_text=f"{reason_desc} の学習曲線",
                                        title_x=0.5,
                                        showlegend=True,
                                        hovermode="x unified"
                                    )
                                    
                                    fig.update_xaxes(title_text="Time", row=2, col=1)
                                    fig.update_yaxes(title_text="精度スコア", row=1, col=1)
                                    fig.update_yaxes(title_text="改善度", row=2, col=1)
                                    
                                    st.plotly_chart(fig, use_container_width=True)
                                    
                                    # 統計サマリ
                                    if len(accuracy_scores) > 0:
                                        col1, col2, col3, col4 = st.columns(4)
                                        
                                        with col1:
                                            initial_accuracy = accuracy_scores[0] if accuracy_scores else 0.0
                                            latest_accuracy = accuracy_scores[-1] if accuracy_scores else 0.0
                                            improvement = latest_accuracy - initial_accuracy
                                            st.metric(
                                                "精度スコア改善",
                                                f"{latest_accuracy:.2f}",
                                                delta=f"{improvement:+.2f}"
                                            )
                                        
                                        with col2:
                                            avg_accuracy = sum(accuracy_scores) / len(accuracy_scores) if accuracy_scores else 0.0
                                            st.metric(
                                                "平均精度スコア",
                                                f"{avg_accuracy:.2f}",
                                                delta=f"{len(accuracy_scores)}回の判断"
                                            )
                                        
                                        with col3:
                                            positive_improvements = [i for i in improvements if i > 0]
                                            success_rate = len(positive_improvements) / len(improvements) if improvements else 0.0
                                            st.metric(
                                                "改善成功率",
                                                f"{success_rate:.1%}",
                                                delta=f"{len(positive_improvements)}/{len(improvements)}"
                                            )
                                        
                                        with col4:
                                            avg_improvement = sum(improvements) / len(improvements) if improvements else 0.0
                                            st.metric(
                                                "平均改善度",
                                                f"{avg_improvement:.3f}",
                                                delta="before → after"
                                            )
                                    
                                    st.divider()
                                else:
                                    st.info(f"💡 {reason_desc} のデータがまだ不足しています")
                        else:
                            st.info("💡 Plotlyをインストールすると学習曲線グラフが表示されます: `pip install plotly`")
                    else:
                        st.info("💡 学習曲線データがまだありません")
                elif curve_data.get("status") == "no_data":
                    st.info(f"💡 学習曲線データがまだありません: {curve_data.get('message', '')}")
                else:
                    error_msg = curve_data.get('message', 'Unknown error')
                    if error_msg == 'Unknown error':
                        st.info("💡 学習曲線データがまだありません（自動チューニングが実行されると表示されます）")
                    else:
                        st.warning(f"⚠️ 学習曲線取得失敗: {error_msg}")
            else:
                st.warning("⚠️ 学習曲線を取得できませんでした")
        else:
            st.info("💡 requestsライブラリが必要です")
    except Exception as e:
        st.info(f"💡 学習曲線の取得に失敗: {e}")
    
    st.divider()
    
    # 🧠 人格×判断理由マトリクス
    st.subheader("🧠 Persona × Reason Matrix (人格×判断理由 戦略マトリクス)")
    
    try:
        if REQUESTS_AVAILABLE:
            matrix_resp = requests.get(
                f"{api_base}/exploration-mode/persona-reason-matrix",
                params={"limit": 50},
                timeout=5
            )
            if matrix_resp.status_code == 200:
                matrix_data = matrix_resp.json()
                
                if matrix_data.get("status") == "ok":
                    matrix = matrix_data.get("matrix", {})
                    total_records = matrix_data.get("total_records_analyzed", 0)
                    
                    if matrix:
                        st.info(f"📊 分析対象: {total_records}件の判断 | 人格数: {len(matrix)}種類")
                        
                        # 理由名のマッピング
                        reason_names = {
                            "low_success_rate": "成功率低下検知",
                            "low_stability": "安定性低下検知",
                            "high_performance": "高パフォーマンス検知"
                        }
                        
                        # マトリクス形式で表示
                        if PANDAS_AVAILABLE:
                            import pandas as pd
                            
                            # マトリクスデータを整形
                            matrix_rows = []
                            for persona, reasons in matrix.items():
                                for reason_key, stats in reasons.items():
                                    reason_name = reason_names.get(reason_key, reason_key)
                                    matrix_rows.append({
                                        "人格": persona.upper(),
                                        "判断理由": reason_name,
                                        "判断回数": stats.get("count", 0),
                                        "評価": stats.get("evaluation", "N/A"),
                                        "精度スコア": f"{stats.get('accuracy_score', 0):.2f}",
                                        "切替後成功率": f"{stats.get('avg_success_rate', 0):.1%}",
                                        "成功率改善": f"{stats.get('avg_improvement', 0):.2%}",
                                        "ELO変動": f"{stats.get('avg_elo_delta', 0):+.2f}",
                                        "健全率": f"{stats.get('healthy_rate', 0):.1%}"
                                    })
                            
                            if matrix_rows:
                                df_matrix = pd.DataFrame(matrix_rows)
                                st.dataframe(df_matrix, use_container_width=True, hide_index=True)
                                
                                # 評価別のサマリ
                                st.markdown("### 💡 戦略的インサイト")
                                
                                # 各人格で最も評価が高い理由
                                for persona in sorted(matrix.keys()):
                                    reasons = matrix.get(persona, {})
                                    if not reasons:
                                        continue
                                    
                                    # 精度スコアでソート
                                    sorted_reasons = sorted(
                                        reasons.items(),
                                        key=lambda x: x[1].get("accuracy_score", 0),
                                        reverse=True
                                    )
                                    
                                    if sorted_reasons:
                                        best_reason_key, best_stats = sorted_reasons[0]
                                        best_reason_name = reason_names.get(best_reason_key, best_reason_key)
                                        evaluation = best_stats.get("evaluation", "")
                                        
                                        persona_emoji = "🛡️" if persona == "safe" else "⚡"
                                        
                                        st.write(
                                            f"{persona_emoji} **{persona.upper()}人格**: "
                                            f"最も信頼できる判断理由は **{best_reason_name}** "
                                            f"({evaluation}, 精度: {best_stats.get('accuracy_score', 0):.2f}, "
                                            f"判断回数: {best_stats.get('count', 0)}回)"
                                        )
                                
                                # 危険な組み合わせを検出
                                danger_combos = []
                                for persona, reasons in matrix.items():
                                    for reason_key, stats in reasons.items():
                                        if stats.get("evaluation") == "× Poor" and stats.get("count", 0) >= 2:
                                            reason_name = reason_names.get(reason_key, reason_key)
                                            danger_combos.append(f"{persona.upper()} × {reason_name}")
                                
                                if danger_combos:
                                    st.warning(
                                        f"⚠️ **避けるべき組み合わせ**（精度が低い）:\n"
                                        + "\n".join([f"- {combo}" for combo in danger_combos])
                                    )
                                
                                # 最強の組み合わせ
                                all_combos = []
                                for persona, reasons in matrix.items():
                                    for reason_key, stats in reasons.items():
                                        reason_name = reason_names.get(reason_key, reason_key)
                                        all_combos.append({
                                            "combo": f"{persona.upper()} × {reason_name}",
                                            "accuracy": stats.get("accuracy_score", 0),
                                            "count": stats.get("count", 0)
                                        })
                                
                                if all_combos:
                                    best_combo = max(
                                        [c for c in all_combos if c["count"] >= 2],
                                        key=lambda x: x["accuracy"],
                                        default=None
                                    )
                                    if best_combo:
                                        st.success(
                                            f"🏆 **最強の組み合わせ**: {best_combo['combo']} "
                                            f"(精度: {best_combo['accuracy']:.2f}, "
                                            f"判断回数: {best_combo['count']}回)"
                                        )
                        else:
                            # pandasがない場合は表形式で表示
                            for persona, reasons in sorted(matrix.items()):
                                st.write(f"### {persona.upper()} 人格")
                                for reason_key, stats in reasons.items():
                                    reason_name = reason_names.get(reason_key, reason_key)
                                    evaluation = stats.get("evaluation", "")
                                    st.write(f"**{reason_name}** ({evaluation})")
                                    st.write(f"- 判断回数: {stats.get('count', 0)} | 精度スコア: {stats.get('accuracy_score', 0):.2f}")
                                    st.write(f"- 切替後成功率: {stats.get('avg_success_rate', 0):.1%} | 改善: {stats.get('avg_improvement', 0):.2%}")
                                    st.write("---")
                    else:
                        st.info("💡 マトリクスデータがまだありません")
                elif matrix_data.get("status") == "no_data":
                    st.info(f"💡 マトリクスデータがまだありません: {matrix_data.get('message', '')}")
                else:
                    error_msg = matrix_data.get('message', 'Unknown error')
                    if error_msg == 'Unknown error':
                        st.info("💡 マトリクスデータがまだありません（人格切替履歴とmetrics_afterが記録されると表示されます）")
                    else:
                        st.warning(f"⚠️ マトリクス取得失敗: {error_msg}")
            else:
                st.warning("⚠️ マトリクスを取得できませんでした")
        else:
            st.info("💡 requestsライブラリが必要です")
    except Exception as e:
        st.info(f"💡 マトリクスの取得に失敗: {e}")
    
    st.divider()
    
    # 📈 成長曲線グラフ（人格色分け版）
    st.subheader("📈 Growth Curve (成長曲線) - Persona Colored")
    
    try:
        # LoopHeal履歴を読み込む
        loopheal_history = load_loopheal_history(BASE, max_files=20)
        
        # 探索モード履歴を取得（API利用可能な場合）
        mode_history = []
        current_effective_mode = "safe"
        switch_timestamps = []
        
        if REQUESTS_AVAILABLE:
            try:
                api_base_env = os.getenv("COMMANDER_API_BASE", "http://127.0.0.1:8010")
                mode_resp = requests.get(f"{api_base_env}/api/factory/exploration-mode/status", timeout=5)
                if mode_resp.status_code == 200:
                    mode_data = mode_resp.json()
                    if mode_data.get("status") == "ok":
                        mode_history = mode_data.get("mode_history", [])
                        if mode_data.get("current_mode") == "hybrid":
                            current_effective_mode = mode_data.get("hybrid", {}).get("effective_mode", "safe")
                        else:
                            current_effective_mode = mode_data.get("current_mode", "safe")
            except Exception:
                pass  # API取得失敗は無視（グラフは表示する）
        
        if loopheal_history and PANDAS_AVAILABLE:
            import pandas as pd
            
            df = pd.DataFrame(loopheal_history)
            
            if len(df) > 0:
                # タイムスタンプをインデックスに設定
                df["time"] = pd.to_datetime(df["completed_at"], errors="coerce")
                df = df.set_index("time").sort_index()
                
                # 各データポイントにeffective_modeを割り当て
                df["effective_mode"] = current_effective_mode  # デフォルト値
                
                # 切替履歴からeffective_modeを時系列で割り当て
                if mode_history:
                    # 切替履歴を時系列でソート
                    sorted_history = sorted(
                        mode_history,
                        key=lambda x: x.get("changed_at", ""),
                        reverse=False
                    )
                    
                    # 各LoopHeal実行時点でのeffective_modeを決定
                    for idx, row in df.iterrows():
                        row_time = idx
                        if isinstance(row_time, str):
                            row_time = pd.to_datetime(row_time)
                        
                        # この時点で最も新しい切替を探す
                        assigned_mode = None
                        for switch in sorted_history:
                            switch_ts_str = switch.get("changed_at", "")
                            if switch_ts_str:
                                try:
                                    switch_time = pd.to_datetime(switch_ts_str)
                                    if switch_time <= row_time:
                                        # 切替後のモードを取得
                                        new_mode = switch.get("new_mode") or switch.get("mode")
                                        
                                        if new_mode == "hybrid":
                                            # Hybridモードの場合、effective_modeを取得（履歴に含まれている）
                                            assigned_mode = switch.get("effective_mode")
                                            # 含まれていない場合は、切替理由から推測
                                            if not assigned_mode:
                                                reason = switch.get("reason", "")
                                                if "high_performance" in reason or "aggressive" in reason.lower():
                                                    assigned_mode = "aggressive"
                                                else:
                                                    assigned_mode = "safe"  # デフォルト
                                        else:
                                            # Safe/Aggressive モードの場合はそのまま
                                            assigned_mode = new_mode
                                except Exception:
                                    pass  # 日時パース失敗は無視
                        
                        # 切替履歴がない場合は、現在のeffective_modeを使用
                        if not assigned_mode:
                            assigned_mode = current_effective_mode
                        
                        if assigned_mode:
                            df.at[idx, "effective_mode"] = assigned_mode
                else:
                    # 切替履歴がない場合、全体を現在のeffective_modeに設定
                    df["effective_mode"] = current_effective_mode
                
                # 色マッピング
                mode_colors = {
                    "safe": "#1f77b4",      # 青
                    "aggressive": "#d62728",  # 赤
                    "hybrid": "#2ca02c"      # 緑（Hybrid自体は表示されないが、フォールバック用）
                }
                
                # Plotlyでグラフを作成（色分け対応）
                if PLOTLY_AVAILABLE:
                    fig = make_subplots(
                        rows=2, cols=1,
                        subplot_titles=("Success Rate (成功率)", "ELO Delta (成長量)"),
                        vertical_spacing=0.15,
                        row_heights=[0.5, 0.5]
                    )
                    
                    # effective_modeごとにデータを分割してプロット
                    for mode in ["safe", "aggressive"]:
                        mode_data = df[df["effective_mode"] == mode]
                        if len(mode_data) > 0:
                            color = mode_colors.get(mode, "#808080")
                            
                            # Success Rate
                            fig.add_trace(
                                go.Scatter(
                                    x=mode_data.index,
                                    y=mode_data["success_rate"],
                                    mode="lines+markers",
                                    name=f"Success Rate ({mode.upper()})",
                                    line=dict(color=color, width=2),
                                    marker=dict(size=6),
                                    legendgroup=mode,
                                    showlegend=True
                                ),
                                row=1, col=1
                            )
                            
                            # ELO Delta
                            fig.add_trace(
                                go.Scatter(
                                    x=mode_data.index,
                                    y=mode_data["elo_delta"],
                                    mode="lines+markers",
                                    name=f"ELO Delta ({mode.upper()})",
                                    line=dict(color=color, width=2),
                                    marker=dict(size=6),
                                    legendgroup=mode,
                                    showlegend=True
                                ),
                                row=2, col=1
                            )
                    
                    # 切替点に垂直線を追加
                    for switch in sorted_history if mode_history else []:
                        switch_ts_str = switch.get("changed_at", "")
                        if switch_ts_str:
                            try:
                                switch_time = pd.to_datetime(switch_ts_str)
                                if df.index.min() <= switch_time <= df.index.max():
                                    # 切替情報を取得
                                    prev_mode = switch.get("previous_mode", "?")
                                    new_mode = switch.get("mode", "?")
                                    effective_mode = switch.get("effective_mode")
                                    
                                    # Hybrid切替の場合はeffective_modeも表示
                                    if new_mode == "hybrid" and effective_mode:
                                        switch_label = f"{prev_mode} → {effective_mode}"
                                    else:
                                        switch_label = f"{prev_mode} → {new_mode}"
                                    
                                    # Success Rate グラフに縦線
                                    fig.add_vline(
                                        x=switch_time,
                                        line_dash="dash",
                                        line_color="gray",
                                        opacity=0.5,
                                        annotation_text=f"Switch: {switch_label}",
                                        annotation_position="top",
                                        row=1, col=1
                                    )
                                    # ELO Delta グラフに縦線
                                    fig.add_vline(
                                        x=switch_time,
                                        line_dash="dash",
                                        line_color="gray",
                                        opacity=0.5,
                                        row=2, col=1
                                    )
                            except Exception:
                                pass  # 日時パース失敗は無視
                    
                    # グラフレイアウト調整
                    fig.update_layout(
                        height=600,
                        title_text="Growth Curve with Persona (人格による色分け)",
                        title_x=0.5,
                        showlegend=True,
                        hovermode="x unified"
                    )
                    
                    fig.update_xaxes(title_text="Time", row=2, col=1)
                    fig.update_yaxes(title_text="Success Rate", row=1, col=1)
                    fig.update_yaxes(title_text="ELO Delta", row=2, col=1)
                    
                    st.plotly_chart(fig, use_container_width=True)
                    
                    # 凡例説明
                    st.caption("🎨 **色分け**: 🛡️ SAFE (青) / ⚡ AGGRESSIVE (赤) | 破線: 人格切替時点")
                else:
                    # Plotlyがない場合は従来の表示
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.line_chart(
                            df["success_rate"],
                            use_container_width=True,
                            height=200
                        )
                        st.caption("Success Rate (成功率) - 目標: 1.0")
                    
                    with col2:
                        st.line_chart(
                            df["elo_delta"],
                            use_container_width=True,
                            height=200
                        )
                        st.caption("ELO Delta (成長量) - プラス方向が成長")
                    
                    st.info("💡 Plotlyをインストールすると、人格による色分けグラフが表示されます: `pip install plotly`")
                
                # 成長スコア計算
                if len(df) >= 2:
                    latest_success = df["success_rate"].iloc[-1]
                    avg_elo_delta = df["elo_delta"].mean()
                    
                    # effective_mode別の統計
                    safe_data = df[df["effective_mode"] == "safe"]
                    aggressive_data = df[df["effective_mode"] == "aggressive"]
                    
                    col1, col2, col3, col4, col5 = st.columns(5)
                    with col1:
                        st.metric("Total Executions", len(df))
                    with col2:
                        avg_success = df["success_rate"].mean()
                        st.metric("Avg Success Rate", f"{avg_success:.2%}")
                    with col3:
                        if len(safe_data) > 0:
                            safe_success = safe_data["success_rate"].mean()
                            st.metric("🛡️ SAFE Avg Success", f"{safe_success:.2%}")
                    with col4:
                        if len(aggressive_data) > 0:
                            aggressive_success = aggressive_data["success_rate"].mean()
                            st.metric("⚡ AGGRESSIVE Avg Success", f"{aggressive_success:.2%}")
                    with col5:
                        total_improvements = df["improvements_applied"].sum()
                        st.metric("Total Improvements", total_improvements)
            else:
                st.info("📊 LoopHeal履歴がまだありません。自律ループが実行されるとデータが表示されます。")
        elif not PANDAS_AVAILABLE:
            st.warning("💡 pandasがインストールされていません。グラフ表示には pandas が必要です。")
        else:
            st.info("📊 LoopHeal履歴がまだありません。自律ループが実行されるとデータが表示されます。")
    except Exception as e:
        st.warning(f"成長曲線の読み込みに失敗: {e}")
        import traceback
        st.code(traceback.format_exc())
    
    st.divider()
    
    # 📋 LoopHeal実行履歴テーブル
    st.subheader("📋 LoopHeal Execution History (実行履歴)")
    
    try:
        loopheal_history = load_loopheal_history(BASE, max_files=20)
        
        if loopheal_history:
            # 最新5件を表示
            recent_history = loopheal_history[-5:]
            
            if PANDAS_AVAILABLE:
                import pandas as pd
                df_history = pd.DataFrame(recent_history)
                
                # 表示用にカラムを選択・整形
                display_df = df_history[[
                    "completed_at",
                    "success_rate",
                    "elo_delta",
                    "iterations",
                    "improvements_applied",
                    "execution_time_ms",
                    "overall_status"
                ]].copy()
                
                display_df.columns = [
                    "実行時刻",
                    "成功率",
                    "ELO Delta",
                    "反復回数",
                    "改善数",
                    "実行時間(ms)",
                    "ステータス"
                ]
                
                # 成功率をパーセント表示
                display_df["成功率"] = display_df["成功率"].apply(lambda x: f"{x:.1%}")
                
                st.dataframe(display_df, use_container_width=True, hide_index=True)
            else:
                # pandasが無い場合は簡易表示
                for item in recent_history:
                    st.json({
                        "実行時刻": item["completed_at"],
                        "成功率": f"{item['success_rate']:.1%}",
                        "ELO Delta": item["elo_delta"],
                        "反復回数": item["iterations"]
                    })
        else:
            st.info("実行履歴がまだありません。")
    except Exception as e:
        st.warning(f"実行履歴の読み込みに失敗: {e}")
    
    st.divider()
    st.subheader("Optimizer Parameters")
    st.json(opt)
    
    st.info(
        "**BatchOptimizer** は、LoopHeal (PDCA) の実行結果を自動的に反映して "
        "batch_size / interval_seconds を動的に調整します。\n\n"
        "**Self-Loop Mode** を有効化すると、PDCA×Auto-Tuningが完全自律で永続循環します。\n\n"
        "**Growth Dashboard** では、LoopHeal実行履歴から成長曲線とメトリクス推移を可視化します。"
    )

if __name__ == "__main__":
    main()

