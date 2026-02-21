"""
NoStall & Mini Services GUI Manager
Streamlitベースの統合管理GUI
"""

import streamlit as st
import requests
import subprocess
import json
import time
from datetime import datetime
from pathlib import Path
import sys

# 設定
HUB_URL = "http://127.0.0.1:8100"
MINI_MANAGER_PATH = Path(__file__).parent / "no_stall_ai" / "no_stall" / "mini_manager.py"
NOSTALL_LAB_PATH = Path(__file__).parent.parent.parent / "nostall-lab" / "controller.py"

# ページ設定
st.set_page_config(
    page_title="NoStall & Mini Manager",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded"
)

# カスタムCSS
st.markdown("""
<style>
    .status-active { color: #28a745; font-weight: bold; }
    .status-idle { color: #ffc107; font-weight: bold; }
    .status-stale { color: #dc3545; font-weight: bold; }
    .status-unknown { color: #6c757d; font-weight: bold; }
    .metric-card {
        background-color: #f8f9fa;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #007bff;
    }
</style>
""", unsafe_allow_html=True)

# セッション状態の初期化
if 'auto_refresh' not in st.session_state:
    st.session_state.auto_refresh = True
if 'refresh_interval' not in st.session_state:
    st.session_state.refresh_interval = 5
if 'show_swarm_creator' not in st.session_state:
    st.session_state.show_swarm_creator = False
if 'show_bottleneck_analysis' not in st.session_state:
    st.session_state.show_bottleneck_analysis = False
if 'show_llm_detection' not in st.session_state:
    st.session_state.show_llm_detection = False
if 'show_swarm_logs' not in st.session_state:
    st.session_state.show_swarm_logs = False
if 'show_swarm_summary' not in st.session_state:
    st.session_state.show_swarm_summary = False

def check_hub_status():
    """Hub APIのステータスを確認"""
    try:
        response = requests.get(f"{HUB_URL}/api/status", timeout=2)
        if response.status_code == 200:
            return True, response.json()
        return False, None
    except:
        return False, None

def get_mini_status():
    """Miniサービスのステータスを取得"""
    try:
        response = requests.get(f"{HUB_URL}/api/minis/status", timeout=2)
        if response.status_code == 200:
            return response.json()
        return None
    except:
        return None

def start_mini_services():
    """Miniサービスを起動"""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "no_stall_ai.no_stall.mini_manager", "start"],
            cwd=Path(__file__).parent,
            capture_output=True,
            text=True,
            timeout=30
        )
        return result.returncode == 0, result.stdout, result.stderr
    except Exception as e:
        return False, "", str(e)

def stop_mini_services():
    """Miniサービスを停止"""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "no_stall_ai.no_stall.mini_manager", "stop"],
            cwd=Path(__file__).parent,
            capture_output=True,
            text=True,
            timeout=30
        )
        return result.returncode == 0, result.stdout, result.stderr
    except Exception as e:
        return False, "", str(e)

def start_nostall():
    """NoStallを起動"""
    try:
        result = subprocess.Popen(
            [sys.executable, str(NOSTALL_LAB_PATH), "--auto-cycle", "--loops", "3"],
            cwd=NOSTALL_LAB_PATH.parent,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        return True, result
    except Exception as e:
        return False, None

# メインUI
st.title("🚀 NoStall & Mini Services Manager")
st.markdown("---")

# サイドバー
with st.sidebar:
    st.header("⚙️ 設定")
    
    st.session_state.auto_refresh = st.checkbox(
        "自動更新", 
        value=st.session_state.auto_refresh
    )
    
    st.session_state.refresh_interval = st.slider(
        "更新間隔（秒）",
        min_value=1,
        max_value=30,
        value=st.session_state.refresh_interval,
        step=1
    )
    
    st.markdown("---")
    st.header("🎮 操作")
    
    if st.button("🔄 ステータス更新", use_container_width=True):
        st.rerun()
    
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("▶️ Mini起動", use_container_width=True):
            with st.spinner("Miniサービスを起動中..."):
                success, stdout, stderr = start_mini_services()
                if success:
                    st.success("起動しました")
                    st.code(stdout)
                else:
                    st.error("起動に失敗しました")
                    st.code(stderr)
    
    with col2:
        if st.button("⏹️ Mini停止", use_container_width=True):
            with st.spinner("Miniサービスを停止中..."):
                success, stdout, stderr = stop_mini_services()
                if success:
                    st.success("停止しました")
                    st.code(stdout)
                else:
                    st.error("停止に失敗しました")
                    st.code(stderr)
    
    with col3:
        if st.button("🐜 大量生成", use_container_width=True):
            st.session_state.show_swarm_creator = True
    
    if st.button("🚀 NoStall起動", use_container_width=True):
        with st.spinner("NoStallを起動中..."):
            success, process = start_nostall()
            if success:
                st.success("NoStallを起動しました")
            else:
                st.error("起動に失敗しました")
    
    st.markdown("---")
    st.header("🐜 アリ構造ログ")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("📊 アリ構造ログビューアー", use_container_width=True):
            st.session_state.show_swarm_logs = True
    
    with col2:
        if st.button("📄 サマリーレポート", use_container_width=True):
            st.session_state.show_swarm_summary = True
    
    if st.session_state.get("show_swarm_logs", False):
        with st.expander("🐜 アリ構造ログ詳細", expanded=True):
            try:
                sys.path.insert(0, str(Path(__file__).parent))
                from no_stall_ai.no_stall.mini_services.swarm_log_viewer import SwarmLogViewer
                
                viewer = SwarmLogViewer()
                status = viewer.get_swarm_status()
                
                categorized = status["categorized"]
                stats = status["statistics"]
                
                # 役割別表示
                role_names = {
                    "worker": "👷 Worker (Clarify)",
                    "builder": "🏗️ Builder (Commit)",
                    "scout": "🔍 Scout (Inspector)",
                    "queen": "👑 Queen (Reviewer)",
                    "optimizer": "⚡ Optimizer",
                }
                
                for role, role_name in role_names.items():
                    if role in categorized and categorized[role]:
                        role_stats = stats["by_role"].get(role, {})
                        
                        st.markdown(f"### {role_name}")
                        col1, col2, col3, col4 = st.columns(4)
                        with col1:
                            st.metric("総数", role_stats.get("count", 0))
                        with col2:
                            st.metric("アクティブ", role_stats.get("active", 0))
                        with col3:
                            st.metric("異常", role_stats.get("stale", 0))
                        with col4:
                            health_score = role_stats.get("health_score", 0.0)
                            if health_score >= 0.8:
                                st.success(f"ヘルス: {health_score:.2f}")
                            elif health_score >= 0.5:
                                st.warning(f"ヘルス: {health_score:.2f}")
                            else:
                                st.error(f"ヘルス: {health_score:.2f}")
                
                if st.button("❌ 閉じる"):
                    st.session_state.show_swarm_logs = False
                    st.rerun()
            
            except Exception as e:
                st.error(f"❌ ログ取得に失敗しました: {e}")
                st.code(str(e))
    
    if st.session_state.get("show_swarm_summary", False):
        with st.expander("📄 サマリーレポート", expanded=True):
            try:
                sys.path.insert(0, str(Path(__file__).parent))
                from no_stall_ai.no_stall.mini_services.swarm_log_viewer import SwarmLogViewer
                
                viewer = SwarmLogViewer()
                report = viewer.generate_summary_report()
                
                st.markdown(report)
                
                # ダウンロードボタン
                st.download_button(
                    label="📥 レポートをダウンロード",
                    data=report,
                    file_name=f"swarm_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
                    mime="text/markdown",
                )
                
                if st.button("❌ 閉じる"):
                    st.session_state.show_swarm_summary = False
                    st.rerun()
            
            except Exception as e:
                st.error(f"❌ レポート生成に失敗しました: {e}")
                st.code(str(e))
    
    st.markdown("---")
    st.header("🔍 ボトルネック解析")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔍 ボトルネック解析実行", use_container_width=True):
            st.session_state.show_bottleneck_analysis = True
    
    with col2:
        if st.button("🤖 LLM検出・最適化", use_container_width=True):
            st.session_state.show_llm_detection = True
    
    if st.session_state.get("show_llm_detection", False):
        with st.expander("🤖 LLM検出・最適化レコメンド", expanded=True):
            try:
                sys.path.insert(0, str(Path(__file__).parent))
                from no_stall_ai.no_stall.commander_enhanced import EnhancedCommander
                
                commander = EnhancedCommander()
                
                # 使用シナリオ選択
                use_case = st.selectbox(
                    "使用シナリオ",
                    ["general", "code", "analysis", "chat"],
                    index=0
                )
                
                priority = st.selectbox(
                    "優先度",
                    ["performance", "quality", "cost"],
                    index=0
                )
                
                if st.button("🔍 LLM検出実行"):
                    with st.spinner("LLMを検出中..."):
                        result = commander.detect_and_optimize_llms(
                            use_case=use_case,
                            priority=priority,
                        )
                        
                        detection = result.get("detection", {})
                        optimization = result.get("optimization", {})
                        
                        # 検出結果
                        detected_count = detection.get("count", 0)
                        available_count = detection.get("available_count", 0)
                        
                        st.markdown("### 🔍 LLM検出結果")
                        st.metric("検出数", detected_count)
                        st.metric("利用可能", available_count)
                        
                        detected_llms = detection.get("detected_llms", [])
                        if detected_llms:
                            st.markdown("#### 検出されたLLM")
                            for i, llm in enumerate(detected_llms, 1):
                                status_icon = "✅" if llm.get("status") == "available" else "❌"
                                st.write(f"{status_icon} **{i}. {llm.get('name', 'Unknown')}**")
                                st.write(f"   エンドポイント: {llm.get('endpoint')}")
                                st.write(f"   プロバイダー: {llm.get('provider')}")
                                if llm.get("latency_ms"):
                                    st.write(f"   レイテンシ: {llm.get('latency_ms'):.1f}ms")
                                models = llm.get("models", [])
                                if models:
                                    st.write(f"   モデル: {', '.join(models[:3])}{'...' if len(models) > 3 else ''}")
                        
                        # 最適化レコメンド
                        recommended_llm = optimization.get("recommended_llm")
                        if recommended_llm:
                            st.markdown("### 💡 最適化レコメンド")
                            st.success(f"✅ 推奨LLM: {recommended_llm.get('name', 'Unknown')}")
                            
                            # 推奨理由
                            reasoning = optimization.get("reasoning", [])
                            if reasoning:
                                st.markdown("#### 推奨理由")
                                for reason in reasoning:
                                    st.write(f"- {reason}")
                            
                            # 最適化設定
                            settings = optimization.get("optimization_settings", {})
                            if settings:
                                st.markdown("#### 最適化設定")
                                st.code(json.dumps(settings, indent=2, ensure_ascii=False), language="json")
                            
                            # 統合ガイド
                            integration = optimization.get("integration_guide", {})
                            if integration.get("code_example"):
                                st.markdown("#### 統合コード例")
                                st.code(integration["code_example"], language="python")
                            
                            # 代替LLM
                            alternatives = optimization.get("alternative_llms", [])
                            if alternatives:
                                st.markdown("#### 代替LLM")
                                for alt in alternatives:
                                    st.write(f"- {alt.get('name', 'Unknown')} ({alt.get('endpoint')})")
                        else:
                            st.warning("⚠️ 推奨LLMが見つかりませんでした")
                
                if st.button("❌ 閉じる"):
                    st.session_state.show_llm_detection = False
                    st.rerun()
            
            except Exception as e:
                st.error(f"❌ LLM検出に失敗しました: {e}")
                st.code(str(e))
    
    if st.session_state.get("show_bottleneck_analysis", False):
        with st.expander("🔍 ボトルネック解析結果", expanded=True):
            try:
                sys.path.insert(0, str(Path(__file__).parent))
                from no_stall_ai.no_stall.commander_enhanced import EnhancedCommander
                
                commander = EnhancedCommander()
                result = commander.analyze_and_suggest()
                
                analysis = result.get("analysis", {})
                improvements = result.get("improvements", {})
                plan = result.get("plan", {})
                
                # 深刻度表示
                severity = analysis.get("severity", "unknown")
                if severity == "critical":
                    st.error(f"⚠️ 深刻度: {severity.upper()}")
                elif severity == "warning":
                    st.warning(f"⚠️ 深刻度: {severity.upper()}")
                else:
                    st.success(f"✅ 深刻度: {severity.upper()}")
                
                # ボトルネック一覧
                bottlenecks = analysis.get("bottlenecks", [])
                if bottlenecks:
                    st.markdown("### 検出されたボトルネック")
                    for i, bottleneck in enumerate(bottlenecks, 1):
                        btype = bottleneck.get("type", "unknown")
                        severity = bottleneck.get("severity", "unknown")
                        message = bottleneck.get("message", "")
                        impact = bottleneck.get("impact", "")
                        
                        if severity == "critical":
                            st.error(f"**{i}. {btype} ({severity})**")
                        elif severity == "warning":
                            st.warning(f"**{i}. {btype} ({severity})**")
                        else:
                            st.info(f"**{i}. {btype} ({severity})**")
                        
                        st.write(f"   {message}")
                        st.write(f"   影響: {impact}")
                else:
                    st.success("✅ ボトルネックは検出されませんでした")
                
                # 改善提案
                improvement_list = improvements.get("improvements", [])
                if improvement_list:
                    st.markdown("### 💡 改善提案")
                    for i, improvement in enumerate(improvement_list[:5], 1):  # 上位5件
                        priority = improvement.get("priority", "low")
                        description = improvement.get("description", "")
                        auto_applicable = improvement.get("auto_applicable", False)
                        
                        priority_icon = "🔴" if priority == "high" else "🟡" if priority == "medium" else "🟢"
                        auto_icon = "🤖" if auto_applicable else "👤"
                        
                        st.write(f"{priority_icon} {auto_icon} **{i}. {description}**")
                        st.write(f"   優先度: {priority}, 自動適用: {'可能' if auto_applicable else '要確認'}")
                
                # 改善計画
                plan_steps = plan.get("plan", {}).get("steps", [])
                if plan_steps:
                    st.markdown("### 📋 改善計画")
                    for step in plan_steps[:5]:  # 上位5ステップ
                        step_num = step.get("step", 0)
                        description = step.get("description", "")
                        priority = step.get("priority", "low")
                        auto_applicable = step.get("auto_applicable", False)
                        
                        st.write(f"**ステップ {step_num}**: {description}")
                        st.write(f"  優先度: {priority}, 自動適用: {'可能' if auto_applicable else '要確認'}")
                
                if st.button("❌ 閉じる"):
                    st.session_state.show_bottleneck_analysis = False
                    st.rerun()
            
            except Exception as e:
                st.error(f"❌ ボトルネック解析に失敗しました: {e}")
                st.code(str(e))

# 自動更新
if st.session_state.auto_refresh:
    time.sleep(st.session_state.refresh_interval)
    st.rerun()

# Hub APIステータス
st.subheader("📊 Hub API ステータス")
hub_ok, hub_data = check_hub_status()

if hub_ok:
    st.success(f"✅ Hub API は稼働中 (ポート 8100)")
    
    if hub_data:
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("ステータス", hub_data.get("status", "unknown"))
        with col2:
            timestamp = hub_data.get("timestamp", "-")
            st.metric("最終更新", timestamp[:19] if len(timestamp) > 19 else timestamp)
        with col3:
            daemon_data = hub_data.get("data", {})
            st.metric("稼働時間", f"{daemon_data.get('uptime', 0)}h")
        with col4:
            st.metric("異常検出", daemon_data.get("anomalies_detected", 0))
else:
    st.error("❌ Hub API に接続できません (ポート 8100)")

st.markdown("---")

# Miniサービスステータス
st.subheader("🔧 Mini サービス ステータス")

mini_data = get_mini_status()

if mini_data and mini_data.get("minis"):
    minis = mini_data["minis"]
    
    # 統計情報
    col1, col2, col3, col4 = st.columns(4)
    active_count = sum(1 for m in minis.values() if m.get("status") == "active")
    idle_count = sum(1 for m in minis.values() if m.get("status") == "idle")
    stale_count = sum(1 for m in minis.values() if m.get("status") == "stale")
    
    with col1:
        st.metric("総数", len(minis))
    with col2:
        st.metric("アクティブ", active_count, delta=None)
    with col3:
        st.metric("アイドル", idle_count, delta=None)
    with col4:
        st.metric("異常", stale_count, delta=None)
    
    # テーブル表示
    st.markdown("### 詳細一覧")
    
    # データ準備
    table_data = []
    for mini_id, mini_info in minis.items():
        table_data.append({
            "Mini ID": mini_id,
            "ステータス": mini_info.get("status", "unknown"),
            "最終ハートビート": mini_info.get("last_heartbeat", "-"),
            "遅延(秒)": f"{mini_info.get('delay_sec', 0):.2f}",
            "稼働時間(時)": f"{mini_info.get('uptime_hours', 0):.2f}",
        })
    
    # ステータスで色付け
    def color_status(val):
        if val == "active":
            return "background-color: #d4edda"
        elif val == "idle":
            return "background-color: #fff3cd"
        elif val == "stale":
            return "background-color: #f8d7da"
        return ""
    
    import pandas as pd
    df = pd.DataFrame(table_data)
    st.dataframe(
        df.style.applymap(color_status, subset=["ステータス"]),
        use_container_width=True,
        hide_index=True
    )
    
    # フィルター
    st.markdown("### フィルター")
    filter_status = st.selectbox(
        "ステータスでフィルター",
        ["すべて", "active", "idle", "stale", "unknown"]
    )
    
    if filter_status != "すべて":
        filtered_df = df[df["ステータス"] == filter_status]
        st.dataframe(filtered_df, use_container_width=True, hide_index=True)
    
else:
    st.warning("⚠️ Miniサービスのステータスを取得できませんでした")

st.markdown("---")

# Mini大量生成モーダル
if st.session_state.show_swarm_creator:
    with st.expander("🐜 Mini大量生成", expanded=True):
        st.markdown("### システムキャパシティ")
        
        try:
            sys.path.insert(0, str(Path(__file__).parent))
            from no_stall_ai.no_stall.mini_swarm_manager import MiniSwarmManager
            
            swarm_manager = MiniSwarmManager()
            capacity = swarm_manager.get_system_capacity()
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("CPU物理コア", capacity['cpu']['physical_cores'])
            with col2:
                st.metric("メモリ", f"{capacity['memory']['total_gb']:.1f}GB")
            with col3:
                st.metric("推奨Mini数", capacity['recommendations']['mini_count_safe'])
            
            st.info(f"💡 推奨: {capacity['recommendations']['mini_count_safe']}体（安全）、最大: {capacity['recommendations']['mini_count_max']}体")
            
            st.markdown("### テンプレート選択")
            
            template_tabs = st.tabs(["✨ 最適化", "10体構成", "50体構成", "カスタム"])
            
            with template_tabs[0]:
                st.markdown("**PCスペックに基づく自動最適化**")
                
                # 最適化推奨を取得
                recommendation = swarm_manager.get_optimization_recommendation()
                
                # 推奨情報を表示
                col1, col2 = st.columns(2)
                with col1:
                    st.metric("推奨Mini数", recommendation['recommended_count'])
                    st.metric("最適値", recommendation['optimal_count'])
                with col2:
                    st.metric("安全値", recommendation['safe_count'])
                    st.metric("最大値", recommendation['max_count'])
                
                # 推奨アクション
                rec_action = recommendation['recommendation']
                if rec_action == "increase":
                    st.success("💡 システムに余裕があります。Mini数を増やすことを推奨します。")
                elif rec_action == "reduce":
                    st.warning("⚠️ システム負荷が高いです。Mini数を減らすことを推奨します。")
                else:
                    st.info("✅ 現在の負荷は適切です。")
                
                # 推奨構成を表示
                st.markdown("### 推奨構成")
                comp = recommendation['composition']
                comp_df = {
                    "タイプ": ["Clarify", "Commit", "Inspector", "Reviewer", "Optimizer"],
                    "推奨数": [comp['clarify'], comp['commit'], comp['inspector'], comp['reviewer'], comp['optimizer']],
                    "比率": ["60%", "20%", "10%", "6%", "4%"]
                }
                import pandas as pd
                st.dataframe(pd.DataFrame(comp_df), use_container_width=True, hide_index=True)
                
                # 根拠を表示
                with st.expander("📊 最適化の根拠"):
                    for key, value in recommendation['reasoning'].items():
                        st.text(f"{key}: {value}")
                
                # 生成ボタン
                target_count = st.number_input(
                    "目標Mini数（推奨値を変更する場合）",
                    min_value=10,
                    max_value=recommendation['max_count'],
                    value=recommendation['recommended_count'],
                    step=5
                )
                
                if st.button("✨ 最適化構成を作成", use_container_width=True):
                    with st.spinner("最適化された構成を作成中..."):
                        result = swarm_manager.create_optimized_swarm(target_count=target_count)
                        st.success(f"✅ {result['count']}個のMiniを作成しました")
                        
                        # 詳細を表示
                        with st.expander("作成されたMini一覧"):
                            for i, mini_name in enumerate(result['created_minis'], 1):
                                st.text(f"{i}. {mini_name}")
                        
                        st.session_state.show_swarm_creator = False
                        st.rerun()
            
            with template_tabs[1]:
                st.markdown("""
                **Mini10体構成テンプレート**
                - Clarify: 4体
                - Commit: 3体
                - Inspector: 1体
                - Reviewer: 1体
                - Optimizer: 1体
                """)
                if st.button("✅ 10体構成を作成", use_container_width=True):
                    with st.spinner("作成中..."):
                        created = swarm_manager.create_template_10()
                        st.success(f"✅ {len(created)}個のMiniを作成しました")
                        st.session_state.show_swarm_creator = False
                        st.rerun()
            
            with template_tabs[1]:
                st.markdown("""
                **Mini50体構成（アリ構造フル実装）**
                - Worker (Clarify): 30体
                - Builder (Commit): 10体
                - Scout (Inspector): 5体
                - Queen (Reviewer): 3体
                - Optimizer: 2体
                """)
                if st.button("✅ 50体構成を作成", use_container_width=True):
                    with st.spinner("作成中..."):
                        created = swarm_manager.create_swarm_50()
                        st.success(f"✅ {len(created)}個のMiniを作成しました")
                        st.session_state.show_swarm_creator = False
                        st.rerun()
            
            with template_tabs[2]:
                st.markdown("**カスタム構成**")
                col1, col2 = st.columns(2)
                with col1:
                    clarify_count = st.number_input("Clarify", min_value=0, value=0)
                    commit_count = st.number_input("Commit", min_value=0, value=0)
                    inspector_count = st.number_input("Inspector", min_value=0, value=0)
                with col2:
                    reviewer_count = st.number_input("Reviewer", min_value=0, value=0)
                    optimizer_count = st.number_input("Optimizer", min_value=0, value=0)
                
                total = clarify_count + commit_count + inspector_count + reviewer_count + optimizer_count
                st.metric("合計", f"{total}体")
                
                if st.button("✅ カスタム構成を作成", use_container_width=True, disabled=total==0):
                    with st.spinner("作成中..."):
                        created = swarm_manager.create_swarm_custom(
                            clarify_count=clarify_count,
                            commit_count=commit_count,
                            inspector_count=inspector_count,
                            reviewer_count=reviewer_count,
                            optimizer_count=optimizer_count,
                        )
                        st.success(f"✅ {len(created)}個のMiniを作成しました")
                        st.session_state.show_swarm_creator = False
                        st.rerun()
            
            if st.button("❌ 閉じる"):
                st.session_state.show_swarm_creator = False
                st.rerun()
        
        except ImportError as e:
            st.error(f"❌ モジュールのインポートに失敗しました: {e}")
        except Exception as e:
            st.error(f"❌ エラー: {e}")

st.markdown("---")

# DeepSeek統合タブ
st.subheader("🤖 DeepSeek開発アシスタント")

deepseek_tabs = st.tabs(["📊 ステータス", "💬 クイックチャット", "🔗 統合GUI"])

with deepseek_tabs[0]:
    st.info("DeepSeek 8bの統合状況")
    
    # DeepSeek Worker Miniのステータスを確認
    try:
        mini_status = get_mini_status()
        if mini_status and mini_status.get("minis"):
            deepseek_minis = {
                k: v for k, v in mini_status["minis"].items() 
                if "deepseek" in k.lower()
            }
            if deepseek_minis:
                st.success(f"✅ {len(deepseek_minis)}個のDeepSeek Miniサービスが稼働中")
                for mini_id, mini_info in deepseek_minis.items():
                    status = mini_info.get("status", "unknown")
                    st.write(f"- **{mini_id}**: {status}")
            else:
                st.warning("⚠️ DeepSeek Miniサービスが見つかりません")
    except:
        st.warning("⚠️ Miniステータスを取得できませんでした")
    
    st.markdown("""
    ### DeepSeek開発アシスタント機能
    
    - ✅ コードレビュー
    - ✅ コード改善提案
    - ✅ バグ修正提案
    - ✅ ドキュメント生成
    - ✅ テスト生成
    - ✅ チャット機能
    
    **統合GUIを開く**: 右のタブから「🔗 統合GUI」を選択
    """)

with deepseek_tabs[1]:
    st.info("DeepSeek 8bとのクイックチャット")
    
    # DeepSeekアシスタントの初期化（オプション）
    try:
        sys.path.insert(0, str(Path(__file__).parent))
        from no_stall_ai.no_stall.minis.deepseek_dev_assistant import DeepSeekDevAssistant
        
        if 'deepseek_assistant' not in st.session_state:
            st.session_state.deepseek_assistant = None
        
        if st.button("🔌 DeepSeekに接続"):
            try:
                st.session_state.deepseek_assistant = DeepSeekDevAssistant(
                    base_url="http://127.0.0.1:11434/api/generate",
                    model_name="deepseek-chat",
                )
                st.success("✅ DeepSeekに接続しました")
            except Exception as e:
                st.error(f"❌ 接続に失敗しました: {e}")
        
        if st.session_state.deepseek_assistant:
            user_message = st.text_input("質問を入力...")
            if st.button("送信") and user_message:
                with st.spinner("考え中..."):
                    result = st.session_state.deepseek_assistant.chat(user_message)
                    if result.get("status") == "ok":
                        st.success("✅ 回答")
                        st.write(result.get("response", ""))
                    else:
                        st.error(f"エラー: {result.get('error', 'Unknown error')}")
        else:
            st.warning("⚠️ まず「🔌 DeepSeekに接続」をクリックしてください")
    except ImportError:
        st.warning("⚠️ DeepSeek開発アシスタントモジュールが見つかりません")

with deepseek_tabs[2]:
    st.info("統合GUIを開く")
    st.markdown("""
    ### DeepSeek開発アシスタント統合GUI
    
    より詳細な機能を使用するには、専用のGUIを起動してください。
    
    **起動方法:**
    ```powershell
    pwsh -ExecutionPolicy Bypass -File scripts/run_deepseek_dev.ps1
    ```
    
    または
    
    ```bash
    streamlit run deepseek_dev_integration.py --server.port 8502
    ```
    
    ブラウザで `http://127.0.0.1:8502` を開きます。
    
    **機能:**
    - 💬 チャット
    - 🔍 コードレビュー
    - ✨ 改善提案
    - 🐛 バグ修正
    - 📝 ドキュメント生成
    - 🧪 テスト生成
    """)
    
    if st.button("🚀 統合GUIを新しいタブで開く"):
        st.markdown(
            '<a href="http://127.0.0.1:8502" target="_blank">DeepSeek開発アシスタントを開く</a>',
            unsafe_allow_html=True
        )

# ログ表示
st.markdown("---")
st.subheader("📝 ログ")
log_tabs = st.tabs(["Hub API", "Mini Manager", "NoStall"])

with log_tabs[0]:
    st.info("Hub APIのログは直接APIエンドポイントから取得できます")
    if st.button("ログを取得"):
        try:
            # ログ取得のエンドポイントがあれば使用
            st.code("ログ取得機能は実装が必要です")
        except:
            st.error("ログを取得できませんでした")

with log_tabs[1]:
    st.info("Mini Managerのログ")
    if st.button("最新ログを表示"):
        st.code("ログファイルのパスを設定してください")

with log_tabs[2]:
    st.info("NoStallのログ")
    if st.button("最新ログを表示"):
        nostall_log_path = NOSTALL_LAB_PATH.parent / "logs"
        if nostall_log_path.exists():
            log_files = list(nostall_log_path.glob("*.log"))
            if log_files:
                latest_log = max(log_files, key=lambda p: p.stat().st_mtime)
                with open(latest_log, "r", encoding="utf-8") as f:
                    st.code(f.read(), language="text")
            else:
                st.warning("ログファイルが見つかりません")
        else:
            st.warning("ログディレクトリが見つかりません")

# フッター
st.markdown("---")
st.markdown(
    f"<div style='text-align: center; color: #6c757d;'>"
    f"最終更新: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | "
    f"Hub URL: {HUB_URL}"
    f"</div>",
    unsafe_allow_html=True
)

