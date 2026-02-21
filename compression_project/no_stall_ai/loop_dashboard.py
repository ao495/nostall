"""
loop_dashboard.py
NoStall Loop Dashboard - AIループの可視化ダッシュボード

Streamlit ベースのダッシュボードで、AIループの実行履歴を可視化
"""
import streamlit as st
import json
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime
import sys
import subprocess

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from no_stall.loop_logger import LoopLogger
from no_stall.experience_scorer import ExperienceScorer
from no_stall.strategy_map import StrategyMap
from collections import defaultdict

st.set_page_config(
    page_title="NoStall Loop Dashboard",
    page_icon="🔄",
    layout="wide"
)

# タイトル
st.title("🔄 NoStall Zero-Token Loop Dashboard")
st.markdown("**AIループの実行履歴を可視化**")

# Loop Logger の初期化
@st.cache_resource
def get_loop_logger():
    return LoopLogger()

logger = get_loop_logger()

# サイドバー
st.sidebar.title("📊 設定")
limit = st.sidebar.slider("表示するループ数", 10, 1000, 100)
task_type_filter = st.sidebar.selectbox(
    "タスクタイプでフィルタ",
    ["すべて", "create_mini", "fix_error", "check_code", "unknown"]
)

# 自動検証ボタン
st.sidebar.divider()
st.sidebar.markdown("### 🧪 NoStall Self-Test")
if st.sidebar.button("🚀 自動検証開始", use_container_width=True):
    import subprocess
    import tempfile
    from pathlib import Path
    
    with st.sidebar:
        with st.spinner("検証を実行中..."):
            try:
                # run_system_check.pyを実行
                result = subprocess.run(
                    [sys.executable, str(Path(__file__).parent / "run_system_check.py")],
                    capture_output=True,
                    text=True,
                    timeout=300,  # 5分タイムアウト
                )
                
                if result.returncode == 0:
                    st.success("✓ 検証完了")
                    st.info("レポートが生成されました。詳細はターミナルを確認してください。")
                    
                    # 出力を表示
                    if result.stdout:
                        with st.expander("実行ログを表示"):
                            st.code(result.stdout, language="text")
                else:
                    st.error("検証に失敗しました")
                    if result.stderr:
                        st.code(result.stderr, language="text")
            except subprocess.TimeoutExpired:
                st.error("検証がタイムアウトしました（5分以上）")
            except Exception as e:
                st.error(f"エラー: {e}")

st.sidebar.markdown("---")
st.sidebar.caption("💡 自動検証を実行すると、NoStall OSの状態を確認し、レポートを生成します。")

# ループログを取得
@st.cache_data(ttl=5)  # 5秒キャッシュ
def get_loops(limit: int):
    return logger.get_recent_loops(limit=limit)

loops = get_loops(limit=limit)

# タスクタイプでフィルタ
if task_type_filter != "すべて":
    loops = [loop for loop in loops if loop.get("task_type") == task_type_filter]

if not loops:
    st.warning("ループログが見つかりません。ループを実行してください。")
    st.stop()

# 統計情報
stats = logger.get_loop_stats()

# メトリクス表示
col1, col2, col3, col4, col5 = st.columns(5)
with col1:
    st.metric("総ループ数", stats.get("total_loops", 0))
with col2:
    st.metric("成功率", f"{stats.get('success_rate', 0.0):.1%}")
with col3:
    st.metric("平均実行時間", f"{stats.get('avg_duration_ms', 0.0):.1f}ms")
with col4:
    st.metric("平均ステップ数", f"{stats.get('avg_iterations', 0.0):.1f}")
with col5:
    # 経験値スコアを計算
    try:
        scorer = ExperienceScorer()
        total_experience = sum(
            scorer.get_task_experience(task_type).get("total_experience", 0.0)
            for task_type in set([loop.get("task_type", "unknown") for loop in loops])
        )
        st.metric("総経験値", f"{total_experience:.1f}")
    except Exception:
        st.metric("総経験値", "N/A")

st.divider()

# タブ
tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8, tab9, tab10, tab11, tab12, tab13 = st.tabs([
    "📈 概要", "🔄 ルート分析", "⏱️ パフォーマンス", "🎯 Confidence", "🧠 Pattern Map", "📊 成長曲線", "🗺️ 戦略マップ", "🏆 Mini ランキング", "🧬 Evolution Timeline", "🔥 第1波総合ビュー", "📋 詳細ログ", "🌱 OS Evolution Compare", "💬 ZeroToken v2通信コスト"
])

# タブ1: 概要
with tab1:
    st.subheader("ループ実行の概要")
    
    # 成功/失敗の分布
    status_counts = {}
    for loop in loops:
        status = loop.get("status", loop.get("final_status", "unknown"))
        status_counts[status] = status_counts.get(status, 0) + 1
    
    if status_counts:
        fig_status = px.pie(
            values=list(status_counts.values()),
            names=list(status_counts.keys()),
            title="ステータス分布"
        )
        st.plotly_chart(fig_status, use_container_width=True)
    
    # タスクタイプ別の統計
    if stats.get("by_task_type"):
        st.subheader("タスクタイプ別統計")
        task_data = []
        try:
            scorer = ExperienceScorer()
            for task_type, task_stats in stats.get("by_task_type", {}).items():
                experience = scorer.get_task_experience(task_type)
                task_data.append({
                    "タスクタイプ": task_type,
                    "実行回数": task_stats.get("count", 0),
                    "成功率": task_stats.get("success_rate", 0.0) * 100,
                    "経験値": f"{experience.get('total_experience', 0.0):.1f}",
                })
        except Exception:
            for task_type, task_stats in stats.get("by_task_type", {}).items():
                task_data.append({
                    "タスクタイプ": task_type,
                    "実行回数": task_stats.get("count", 0),
                    "成功率": task_stats.get("success_rate", 0.0) * 100,
                    "経験値": "N/A",
                })
        
        if task_data:
            df_tasks = pd.DataFrame(task_data)
            st.dataframe(df_tasks, use_container_width=True)
            
            # 経験値の可視化
            if "経験値" in df_tasks.columns and df_tasks["経験値"].iloc[0] != "N/A":
                try:
                    df_tasks_exp = df_tasks.copy()
                    df_tasks_exp["経験値"] = df_tasks_exp["経験値"].astype(float)
                    fig_exp = px.bar(
                        df_tasks_exp,
                        x="タスクタイプ",
                        y="経験値",
                        title="タスクタイプ別経験値",
                        color="経験値",
                        color_continuous_scale="Viridis"
                    )
                    st.plotly_chart(fig_exp, use_container_width=True)
                except Exception:
                    pass

# タブ2: ルート分析
with tab2:
    st.subheader("ルート別成功率")
    
    # ルート（ステップシーケンス）を集計
    route_stats = {}
    for loop in loops:
        route = "-".join(loop.get("step_sequence", []))
        if not route:
            # step_sequence がない場合は steps から生成
            route = "-".join([step.get("mini", "unknown") for step in loop.get("steps", [])])
        
        if route not in route_stats:
            route_stats[route] = {"total": 0, "success": 0}
        
        route_stats[route]["total"] += 1
        if loop.get("status", loop.get("final_status")) == "done":
            route_stats[route]["success"] += 1
    
    if route_stats:
        route_data = []
        for route, stats_route in route_stats.items():
            route_data.append({
                "ルート": route,
                "実行回数": stats_route["total"],
                "成功回数": stats_route["success"],
                "成功率": (stats_route["success"] / stats_route["total"]) * 100 if stats_route["total"] > 0 else 0
            })
        
        df_routes = pd.DataFrame(route_data)
        df_routes = df_routes.sort_values("実行回数", ascending=False)
        
        # バーチャート
        fig_routes = px.bar(
            df_routes.head(20),
            x="ルート",
            y="成功率",
            color="実行回数",
            title="ルート別成功率（上位20）",
            labels={"成功率": "成功率 (%)"}
        )
        fig_routes.update_xaxes(tickangle=-45)
        st.plotly_chart(fig_routes, use_container_width=True)
        
        st.dataframe(df_routes, use_container_width=True)

# タブ3: パフォーマンス
with tab3:
    st.subheader("Miniごとの平均レイテンシ")
    
    # Miniごとの実行時間を集計
    mini_times = {}
    for loop in loops:
        for step in loop.get("steps", []):
            mini = step.get("mini", "unknown")
            duration = step.get("duration_ms", 0)
            
            if duration > 0:
                if mini not in mini_times:
                    mini_times[mini] = []
                mini_times[mini].append(duration)
    
    if mini_times:
        mini_avg = {mini: sum(times) / len(times) for mini, times in mini_times.items()}
        mini_data = pd.DataFrame([
            {"Mini": mini, "平均実行時間 (ms)": avg}
            for mini, avg in sorted(mini_avg.items(), key=lambda x: x[1], reverse=True)
        ])
        
        fig_mini = px.bar(
            mini_data,
            x="Mini",
            y="平均実行時間 (ms)",
            title="Miniごとの平均実行時間",
            color="平均実行時間 (ms)",
            color_continuous_scale="Viridis"
        )
        st.plotly_chart(fig_mini, use_container_width=True)
        
        st.dataframe(mini_data, use_container_width=True)
    
    # ループごとの実行時間推移
    st.subheader("ループ実行時間の推移")
    loop_times = []
    for i, loop in enumerate(loops):
        loop_times.append({
            "ループ番号": i + 1,
            "実行時間 (ms)": loop.get("duration_ms", 0),
            "ステップ数": loop.get("step_count", loop.get("iterations", 0)),
            "ステータス": loop.get("status", loop.get("final_status", "unknown"))
        })
    
    if loop_times:
        df_times = pd.DataFrame(loop_times)
        fig_times = px.line(
            df_times,
            x="ループ番号",
            y="実行時間 (ms)",
            color="ステータス",
            title="ループ実行時間の推移",
            markers=True
        )
        st.plotly_chart(fig_times, use_container_width=True)

# タブ4: Confidence
with tab4:
    st.subheader("Confidence 推移")
    
    # 各ループの confidence 推移を可視化
    confidence_data = []
    for i, loop in enumerate(loops):
        steps = loop.get("steps", [])
        for j, step in enumerate(steps):
            confidence_data.append({
                "ループID": loop.get("loop_id", f"loop_{i}"),
                "ステップ": j + 1,
                "Mini": step.get("mini", "unknown"),
                "Confidence": step.get("confidence", 0.0)
            })
    
    if confidence_data:
        df_conf = pd.DataFrame(confidence_data)
        
        # ヒートマップ
        pivot_conf = df_conf.pivot_table(
            index="ループID",
            columns="ステップ",
            values="Confidence",
            aggfunc="mean"
        )
        
        fig_heatmap = px.imshow(
            pivot_conf,
            labels=dict(x="ステップ", y="ループID", color="Confidence"),
            title="Confidence ヒートマップ",
            color_continuous_scale="RdYlGn"
        )
        st.plotly_chart(fig_heatmap, use_container_width=True)
        
        # 平均 confidence 推移
        avg_conf_by_step = df_conf.groupby("ステップ")["Confidence"].mean()
        fig_avg_conf = px.line(
            x=avg_conf_by_step.index,
            y=avg_conf_by_step.values,
            title="ステップごとの平均 Confidence",
            labels={"x": "ステップ", "y": "平均 Confidence"}
        )
        st.plotly_chart(fig_avg_conf, use_container_width=True)

# タブ5: Pattern Map
with tab5:
    st.subheader("🧠 Good Pattern Application Map")
    st.markdown("**各ステップで Good Pattern が使われたかを可視化**")
    
    # タスクタイプでフィルタ
    task_types = list(set([loop.get("task_type", "unknown") for loop in loops]))
    selected_task_type = st.selectbox("タスクタイプを選択", ["すべて"] + task_types, key="pattern_map_task_type")
    
    filtered_loops = loops
    if selected_task_type != "すべて":
        filtered_loops = [loop for loop in loops if loop.get("task_type") == selected_task_type]
    
    if filtered_loops:
        # ループ選択
        loop_options = [f"{loop.get('loop_id', 'unknown')} - {loop.get('task_type', 'unknown')} ({loop.get('target', '')})" for loop in filtered_loops]
        selected_loop_idx = st.selectbox("ループを選択", range(len(loop_options)), format_func=lambda x: loop_options[x], key="pattern_map_loop")
        
        if selected_loop_idx is not None:
            selected_loop = filtered_loops[selected_loop_idx]
            steps = selected_loop.get("steps", [])
            
            if steps:
                # Pattern Map を表示
                st.markdown("### Pattern Application Map")
                pattern_map_data = []
                for i, step in enumerate(steps):
                    pattern_applied = step.get("pattern_applied", False)
                    pattern_hash = step.get("pattern_hash", "")
                    pattern_success_rate = step.get("pattern_success_rate", 0.0)
                    mini = step.get("mini", "unknown")
                    result = step.get("result", "unknown")
                    confidence = step.get("confidence", 0.0)
                    
                    pattern_map_data.append({
                        "Step": i + 1,
                        "Mini": mini,
                        "Pattern Applied": "✅ Yes" if pattern_applied else "❌ No",
                        "Pattern Hash": pattern_hash[:16] + "..." if pattern_hash else "N/A",
                        "Pattern Success Rate": f"{pattern_success_rate:.1%}" if pattern_applied else "N/A",
                        "Result": result,
                        "Confidence": f"{confidence:.2f}"
                    })
                
                df_pattern = pd.DataFrame(pattern_map_data)
                st.dataframe(df_pattern, use_container_width=True)
                
                # パターン適用率を計算
                pattern_applied_count = sum(1 for step in steps if step.get("pattern_applied", False))
                pattern_usage_rate = (pattern_applied_count / len(steps)) * 100 if steps else 0
                
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("パターン適用率", f"{pattern_usage_rate:.1f}%")
                with col2:
                    st.metric("パターン適用ステップ数", f"{pattern_applied_count}/{len(steps)}")
                with col3:
                    avg_pattern_success = sum(step.get("pattern_success_rate", 0.0) for step in steps if step.get("pattern_applied", False))
                    avg_pattern_success = avg_pattern_success / pattern_applied_count if pattern_applied_count > 0 else 0
                    st.metric("平均パターン成功率", f"{avg_pattern_success:.1%}")
                
                # パターン適用の可視化
                pattern_visualization = []
                for i, step in enumerate(steps):
                    pattern_visualization.append({
                        "Step": i + 1,
                        "Mini": step.get("mini", "unknown"),
                        "Pattern Applied": step.get("pattern_applied", False)
                    })
                
                df_pattern_viz = pd.DataFrame(pattern_visualization)
                fig_pattern = px.bar(
                    df_pattern_viz,
                    x="Step",
                    y="Mini",
                    color="Pattern Applied",
                    title="Pattern Application by Step",
                    color_discrete_map={True: "#28a745", False: "#dc3545"},
                    labels={"Step": "ステップ", "Mini": "Mini"}
                )
                st.plotly_chart(fig_pattern, use_container_width=True)
            else:
                st.info("このループにはステップ情報がありません。")
    else:
        st.warning("選択したタスクタイプのループが見つかりません。")

# タブ6: 成長曲線（Good Pattern Performance Chart）
with tab6:
    st.subheader("📊 Good Pattern Performance Chart")
    st.markdown("**学習前後のパフォーマンス変化を可視化**")
    
    # タスクタイプでフィルタ
    task_types_growth = list(set([loop.get("task_type", "unknown") for loop in loops]))
    selected_task_type_growth = st.selectbox("タスクタイプを選択（成長曲線）", ["すべて"] + task_types_growth, key="growth_task_type")
    
    filtered_loops_growth = loops
    if selected_task_type_growth != "すべて":
        filtered_loops_growth = [loop for loop in loops if loop.get("task_type") == selected_task_type_growth]
    
    if filtered_loops_growth:
        # ループを時系列でソート
        sorted_loops = sorted(filtered_loops_growth, key=lambda x: x.get("started_at", ""))
        
        # 成長曲線データを構築
        growth_data = []
        for i, loop in enumerate(sorted_loops):
            steps = loop.get("steps", [])
            pattern_applied_count = sum(1 for step in steps if step.get("pattern_applied", False))
            pattern_usage_rate = (pattern_applied_count / len(steps)) * 100 if steps else 0
            
            growth_data.append({
                "Run": i + 1,
                "Step Count": loop.get("step_count", loop.get("iterations", 0)),
                "Duration (ms)": loop.get("duration_ms", 0),
                "Pattern Usage Rate (%)": pattern_usage_rate,
                "Status": loop.get("status", loop.get("final_status", "unknown"))
            })
        
        if growth_data:
            df_growth = pd.DataFrame(growth_data)
            
            # ステップ数の推移
            col1, col2 = st.columns(2)
            with col1:
                fig_steps = px.line(
                    df_growth,
                    x="Run",
                    y="Step Count",
                    color="Status",
                    title="ステップ数の推移",
                    markers=True,
                    labels={"Run": "実行回数", "Step Count": "ステップ数"}
                )
                st.plotly_chart(fig_steps, use_container_width=True)
            
            with col2:
                fig_duration = px.line(
                    df_growth,
                    x="Run",
                    y="Duration (ms)",
                    color="Status",
                    title="実行時間の推移",
                    markers=True,
                    labels={"Run": "実行回数", "Duration (ms)": "実行時間 (ms)"}
                )
                st.plotly_chart(fig_duration, use_container_width=True)
            
            # パターン使用率の推移
            fig_pattern_usage = px.line(
                df_growth,
                x="Run",
                y="Pattern Usage Rate (%)",
                title="パターン使用率の推移",
                markers=True,
                labels={"Run": "実行回数", "Pattern Usage Rate (%)": "パターン使用率 (%)"}
            )
            fig_pattern_usage.add_hline(y=50, line_dash="dash", line_color="gray", annotation_text="50% ライン")
            fig_pattern_usage.add_hline(y=80, line_dash="dash", line_color="green", annotation_text="80% ライン")
            st.plotly_chart(fig_pattern_usage, use_container_width=True)
            
            # 統計情報
            if len(growth_data) >= 3:
                early_runs = growth_data[:3]
                late_runs = growth_data[-3:] if len(growth_data) >= 6 else growth_data[-len(growth_data):]
                
                early_avg_steps = sum(r["Step Count"] for r in early_runs) / len(early_runs)
                late_avg_steps = sum(r["Step Count"] for r in late_runs) / len(late_runs)
                steps_reduction = ((early_avg_steps - late_avg_steps) / early_avg_steps) * 100 if early_avg_steps > 0 else 0
                
                early_avg_duration = sum(r["Duration (ms)"] for r in early_runs) / len(early_runs)
                late_avg_duration = sum(r["Duration (ms)"] for r in late_runs) / len(late_runs)
                duration_reduction = ((early_avg_duration - late_avg_duration) / early_avg_duration) * 100 if early_avg_duration > 0 else 0
                
                early_avg_pattern = sum(r["Pattern Usage Rate (%)"] for r in early_runs) / len(early_runs)
                late_avg_pattern = sum(r["Pattern Usage Rate (%)"] for r in late_runs) / len(late_runs)
                pattern_increase = late_avg_pattern - early_avg_pattern
                
                st.markdown("### 📈 成長統計")
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("ステップ数削減", f"{steps_reduction:.1f}%", f"{early_avg_steps:.1f} → {late_avg_steps:.1f}")
                with col2:
                    st.metric("実行時間削減", f"{duration_reduction:.1f}%", f"{early_avg_duration:.1f}ms → {late_avg_duration:.1f}ms")
                with col3:
                    st.metric("パターン使用率向上", f"{pattern_increase:+.1f}%", f"{early_avg_pattern:.1f}% → {late_avg_pattern:.1f}%")
            
            st.dataframe(df_growth, use_container_width=True)
    else:
        st.warning("選択したタスクタイプのループが見つかりません。")

# タブ7: 戦略マップ
with tab7:
    st.subheader("🗺️ Strategy Map")
    st.markdown("**タスクごとの最適ルート、ルートの派生、Mini ごとの貢献度を可視化**")
    
    strategy_map = StrategyMap()
    
    # タスクタイプでフィルタ
    task_types_strategy = list(set([loop.get("task_type", "unknown") for loop in loops]))
    selected_task_type_strategy = st.selectbox("タスクタイプを選択（戦略マップ）", ["すべて"] + task_types_strategy, key="strategy_task_type")
    
    filtered_loops_strategy = loops
    if selected_task_type_strategy != "すべて":
        filtered_loops_strategy = [loop for loop in loops if loop.get("task_type") == selected_task_type_strategy]
    
    if filtered_loops_strategy:
        # 戦略グラフを構築
        strategy_graph = strategy_map.build_strategy_graph(
            filtered_loops_strategy,
            task_type=selected_task_type_strategy if selected_task_type_strategy != "すべて" else None
        )
        
        # 最適ルートを表示
        st.markdown("### 🎯 最適ルート")
        optimal_route = strategy_graph.get("optimal_route", [])
        if optimal_route:
            st.markdown(f"**{' → '.join(optimal_route)}**")
            st.info(f"このルートは {strategy_graph.get('total_loops', 0)} 回のループ実行から導出されました")
        else:
            st.warning("最適ルートが見つかりませんでした")
        
        # Mini ごとの貢献度
        st.markdown("### 📊 Mini ごとの貢献度")
        contributions = strategy_map.get_mini_contribution(filtered_loops_strategy)
        
        if contributions:
            contrib_data = []
            for contrib in contributions:
                contrib_data.append({
                    "Mini": contrib["mini"],
                    "貢献度スコア": f"{contrib['contribution_score']:.2f}",
                    "パターン使用率": f"{contrib['pattern_usage_rate']:.1f}%",
                    "平均 Confidence": f"{contrib['avg_confidence']:.2f}",
                    "成功貢献度": f"{contrib['success_contribution']:.1f}%",
                    "総ステップ数": contrib["total_steps"],
                })
            
            df_contrib = pd.DataFrame(contrib_data)
            st.dataframe(df_contrib, use_container_width=True)
            
            # 貢献度の可視化
            try:
                df_contrib_viz = df_contrib.copy()
                df_contrib_viz["貢献度スコア"] = df_contrib_viz["貢献度スコア"].astype(float)
                fig_contrib = px.bar(
                    df_contrib_viz,
                    x="Mini",
                    y="貢献度スコア",
                    title="Mini ごとの貢献度",
                    color="貢献度スコア",
                    color_continuous_scale="Viridis"
                )
                st.plotly_chart(fig_contrib, use_container_width=True)
            except Exception:
                pass
        
        # ルートの派生
        st.markdown("### 🔀 ルートの派生")
        route_variations = strategy_graph.get("route_variations", [])
        
        if route_variations:
            for i, variation in enumerate(route_variations[:5]):  # 最大5つまで
                with st.expander(f"派生ルート {i+1}"):
                    st.write(f"**ベースルート**: {' → '.join(variation['base_route'])}")
                    st.write(f"**派生ルート**: {' → '.join(variation['variation_route'])}")
                    st.write(f"**分岐ポイント**: ステップ {variation['branch_point']}")
                    st.write(f"**成功**: {'✅' if variation['success'] else '❌'}")
                    st.write(f"**ステップ数**: {variation['step_count']}")
        else:
            st.info("ルートの派生は検出されませんでした")
        
        # ノードとエッジの情報
        st.markdown("### 🔗 戦略グラフ情報")
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**ノード（Mini）数**:", len(strategy_graph.get("nodes", [])))
        with col2:
            st.write("**エッジ（遷移）数**:", len(strategy_graph.get("edges", [])))
        
        # ノード情報を表示
        nodes = strategy_graph.get("nodes", [])
        if nodes:
            nodes_data = []
            for node in nodes:
                nodes_data.append({
                    "Mini": node["id"],
                    "実行回数": node["count"],
                    "パターン使用率": f"{node['pattern_usage_rate']:.1f}%",
                    "平均 Confidence": f"{node['avg_confidence']:.2f}",
                    "貢献度スコア": f"{node['contribution_score']:.2f}",
                })
            
            df_nodes = pd.DataFrame(nodes_data)
            st.dataframe(df_nodes, use_container_width=True)
    else:
        st.warning("選択したタスクタイプのループが見つかりません。")

# タブ10: 第1波総合ビュー
with tab10:
    st.subheader("🔥 第1波総合ビュー")
    st.markdown("**Self-Correct / MiniScorer / ReActPlanner の統合パフォーマンス**")
    
    # 4分割レイアウト
    col1, col2 = st.columns(2)
    col3, col4 = st.columns(2)
    
    # 左上: Self-Correct 統計
    with col1:
        st.markdown("### 🛡️ Self-Correct 統計（壊れない度）")
        try:
            self_check_stats = {
                "total_steps": 0,
                "self_check_ok": 0,
                "self_check_retries": 0,
                "recovery_success": 0,
            }
            
            for loop in loops:
                steps = loop.get("steps", [])
                for step in steps:
                    self_check = step.get("self_check", {})
                    if self_check:
                        self_check_stats["total_steps"] += 1
                        if self_check.get("ok", True):
                            self_check_stats["self_check_ok"] += 1
                        retries = self_check.get("retries", 0)
                        self_check_stats["self_check_retries"] += retries
                        if not self_check.get("ok", True) and loop.get("status", loop.get("final_status")) == "done":
                            self_check_stats["recovery_success"] += 1
            
            if self_check_stats["total_steps"] > 0:
                recovery_rate = (self_check_stats["recovery_success"] / self_check_stats["total_steps"]) * 100
                avg_retries = self_check_stats["self_check_retries"] / self_check_stats["total_steps"]
                
                st.metric("自動リカバリ成功率", f"{recovery_rate:.1f}%")
                st.metric("平均リトライ回数", f"{avg_retries:.2f}")
                st.metric("Self-Check実行回数", self_check_stats["total_steps"])
            else:
                st.info("Self-Check データがありません。")
        except Exception as e:
            st.warning(f"Self-Check 統計の計算に失敗: {e}")
    
    # 右上: Mini ランキング（第1波後の順位変動）
    with col2:
        st.markdown("### 🎯 Mini ランキング（第1波後）")
        try:
            scorer = ExperienceScorer()
            ranking_data = scorer.get_mini_ranking(loops)
            
            if ranking_data:
                df_ranking = pd.DataFrame([
                    {
                        "順位": idx + 1,
                        "Mini": r["mini"],
                        "スコア": f"{r['score']:.1f}",
                        "パターン使用率": f"{r['pattern_usage_rate']:.1f}%",
                    }
                    for idx, r in enumerate(ranking_data[:10])
                ])
                st.dataframe(df_ranking, use_container_width=True)
            else:
                st.info("ランキングデータがありません。")
        except Exception as e:
            st.warning(f"ランキングの生成に失敗: {e}")
    
    # 左下: タスク別成功率 Before/After
    with col3:
        st.markdown("### 📊 タスク別成功率（第1波適用前後）")
        try:
            # タスクタイプごとに集計
            task_stats = defaultdict(lambda: {"before": [], "after": []})
            
            for loop in loops:
                task_type = loop.get("task_type", "unknown")
                status = loop.get("status", loop.get("final_status", "unknown"))
                success = status == "done"
                
                # 第1波適用判定（簡易版：plan情報があるかどうか）
                has_plan = "plan" in loop or any(step.get("routing") for step in loop.get("steps", []))
                
                if has_plan:
                    task_stats[task_type]["after"].append(success)
                else:
                    task_stats[task_type]["before"].append(success)
            
            comparison_data = []
            for task_type, stats in task_stats.items():
                before_success_rate = sum(stats["before"]) / len(stats["before"]) * 100 if stats["before"] else 0.0
                after_success_rate = sum(stats["after"]) / len(stats["after"]) * 100 if stats["after"] else 0.0
                
                comparison_data.append({
                    "タスクタイプ": task_type,
                    "Before": f"{before_success_rate:.1f}%",
                    "After": f"{after_success_rate:.1f}%",
                    "改善": f"{after_success_rate - before_success_rate:+.1f}%",
                })
            
            if comparison_data:
                df_comparison = pd.DataFrame(comparison_data)
                st.dataframe(df_comparison, use_container_width=True)
            else:
                st.info("比較データがありません。")
        except Exception as e:
            st.warning(f"比較データの生成に失敗: {e}")
    
    # 右下: ReAct Plan の平均ステップ数と成功率
    with col4:
        st.markdown("### 🧠 ReAct Plan 統計（計画立てる度）")
        try:
            plan_stats = {
                "total_plans": 0,
                "total_plan_steps": 0,
                "successful_plans": 0,
            }
            
            for loop in loops:
                plan = loop.get("plan", {})
                if plan:
                    plan_stats["total_plans"] += 1
                    plan_steps = plan.get("steps", [])
                    plan_stats["total_plan_steps"] += len(plan_steps)
                    
                    if loop.get("status", loop.get("final_status")) == "done":
                        plan_stats["successful_plans"] += 1
            
            if plan_stats["total_plans"] > 0:
                avg_plan_steps = plan_stats["total_plan_steps"] / plan_stats["total_plans"]
                plan_success_rate = (plan_stats["successful_plans"] / plan_stats["total_plans"]) * 100
                
                st.metric("計画生成数", plan_stats["total_plans"])
                st.metric("平均計画ステップ数", f"{avg_plan_steps:.1f}")
                st.metric("計画成功率", f"{plan_success_rate:.1f}%")
            else:
                st.info("Plan データがありません。")
        except Exception as e:
            st.warning(f"Plan 統計の計算に失敗: {e}")

# タブ12: OS Evolution Compare（進化比較）
with tab12:
    st.subheader("🌱 OS Evolution Compare")
    st.markdown("**第1波スナップショットと現行バージョンの進化を比較**")
    
    # スナップショット読み込み
    comparator = EvolutionComparator()
    snapshots = comparator.load_snapshots()
    
    if not snapshots.get("baseline"):
        st.warning("⚠️ 第1波スナップショットが見つかりません。`python save_wave1_snapshot.py` を実行してスナップショットを作成してください。")
    else:
        # 現行統計を取得
        current_stats = comparator.get_current_stats(loops)
        
        # 比較結果を計算
        comparison = comparator.compare(snapshots["baseline"], current_stats)
        
        # プロファイル比較
        profile_comparison = None
        if snapshots.get("profile_comparisons"):
            profile_comparison = comparator.compare_profiles(snapshots["profile_comparisons"])
        
        # 1. 成功率比較
        st.markdown("### 📊 成功率比較")
        col1, col2, col3 = st.columns(3)
        
        success_comp = comparison.get("success_rate", {})
        with col1:
            st.metric("ベースライン（第1波）", f"{success_comp.get('baseline', 0.0):.1f}%")
        with col2:
            st.metric("現行バージョン", f"{success_comp.get('current', 0.0):.1f}%")
        with col3:
            improvement = success_comp.get("improvement", 0.0)
            st.metric("改善率", f"{improvement:+.1f}%", delta=f"{improvement:.1f}%")
        
        # 成功率の折れ線グラフ
        if success_comp.get("baseline") is not None and success_comp.get("current") is not None:
            df_success = pd.DataFrame({
                "バージョン": ["第1波（ベースライン）", "現行"],
                "成功率 (%)": [success_comp.get("baseline", 0.0), success_comp.get("current", 0.0)],
            })
            fig_success = px.bar(
                df_success,
                x="バージョン",
                y="成功率 (%)",
                title="成功率の進化",
                color="バージョン",
                color_discrete_map={"第1波（ベースライン）": "#6c757d", "現行": "#28a745"},
            )
            st.plotly_chart(fig_success, use_container_width=True)
        
        st.divider()
        
        # 2. Self-Correct 耐久力比較
        st.markdown("### 🛡️ Self-Correct 耐久力比較")
        sc_comp = comparison.get("self_correct", {})
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("#### 自動リカバリ成功率")
            recovery = sc_comp.get("recovery_rate", {})
            df_recovery = pd.DataFrame({
                "バージョン": ["第1波", "現行"],
                "リカバリ成功率 (%)": [recovery.get("baseline", 0.0), recovery.get("current", 0.0)],
            })
            fig_recovery = px.bar(
                df_recovery,
                x="バージョン",
                y="リカバリ成功率 (%)",
                title="自動リカバリ成功率",
                color="バージョン",
            )
            st.plotly_chart(fig_recovery, use_container_width=True)
        
        with col2:
            st.markdown("#### 平均リトライ回数")
            retries = sc_comp.get("avg_retries", {})
            df_retries = pd.DataFrame({
                "バージョン": ["第1波", "現行"],
                "平均リトライ回数": [retries.get("baseline", 0.0), retries.get("current", 0.0)],
            })
            fig_retries = px.bar(
                df_retries,
                x="バージョン",
                y="平均リトライ回数",
                title="平均リトライ回数（減る方が良い）",
                color="バージョン",
            )
            st.plotly_chart(fig_retries, use_container_width=True)
        
        st.divider()
        
        # 3. Mini ランキング比較
        st.markdown("### 🎯 Mini ランキング比較")
        mini_comp = comparison.get("mini_ranking", {})
        
        rank_changes = mini_comp.get("rank_changes", [])
        if rank_changes:
            df_ranking = pd.DataFrame(rank_changes[:15])
            st.dataframe(df_ranking, use_container_width=True)
            
            # 順位変動ヒートマップ
            top_improvers = mini_comp.get("top_improvers", [])
            top_decliners = mini_comp.get("top_decliners", [])
            
            col1, col2 = st.columns(2)
            with col1:
                if top_improvers:
                    st.markdown("#### 📈 順位が上がったMini（Top 5）")
                    df_improvers = pd.DataFrame(top_improvers)
                    st.dataframe(df_improvers, use_container_width=True)
            
            with col2:
                if top_decliners:
                    st.markdown("#### 📉 順位が下がったMini（Top 5）")
                    df_decliners = pd.DataFrame(top_decliners)
                    st.dataframe(df_decliners, use_container_width=True)
        
        st.divider()
        
        # 4. ReAct Planner 精度比較
        st.markdown("### 🧠 ReAct Planner 精度比較")
        rp_comp = comparison.get("react_planner", {})
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("#### 平均計画ステップ数")
            steps = rp_comp.get("avg_plan_steps", {})
            df_steps = pd.DataFrame({
                "バージョン": ["第1波", "現行"],
                "平均ステップ数": [steps.get("baseline", 0.0), steps.get("current", 0.0)],
            })
            fig_steps = px.bar(
                df_steps,
                x="バージョン",
                y="平均ステップ数",
                title="平均計画ステップ数（減る方が良い）",
                color="バージョン",
            )
            st.plotly_chart(fig_steps, use_container_width=True)
        
        with col2:
            st.markdown("#### 計画成功率")
            success = rp_comp.get("plan_success_rate", {})
            df_plan_success = pd.DataFrame({
                "バージョン": ["第1波", "現行"],
                "計画成功率 (%)": [success.get("baseline", 0.0), success.get("current", 0.0)],
            })
            fig_plan_success = px.bar(
                df_plan_success,
                x="バージョン",
                y="計画成功率 (%)",
                title="計画成功率",
                color="バージョン",
            )
            st.plotly_chart(fig_plan_success, use_container_width=True)
        
        st.divider()
        
        # 5. Pattern Registry 進化比較
        st.markdown("### 🧠 Pattern Registry 進化比較")
        pattern_comp = comparison.get("pattern_registry", {})
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("#### Good Pattern 総数")
            pattern_count = pattern_comp.get("total_good_patterns", {})
            st.metric("ベースライン", pattern_count.get("baseline", 0))
            st.metric("現行", pattern_count.get("current", 0))
            st.metric("成長", pattern_count.get("growth", 0), delta=f"+{pattern_count.get('growth', 0)}")
        
        with col2:
            st.markdown("#### 平均パターン成功率")
            avg_success = pattern_comp.get("avg_success_rate", {})
            df_pattern_success = pd.DataFrame({
                "バージョン": ["第1波", "現行"],
                "平均成功率 (%)": [avg_success.get("baseline", 0.0), avg_success.get("current", 0.0)],
            })
            fig_pattern_success = px.bar(
                df_pattern_success,
                x="バージョン",
                y="平均成功率 (%)",
                title="平均パターン成功率",
                color="バージョン",
            )
            st.plotly_chart(fig_pattern_success, use_container_width=True)
        
        st.divider()
        
        # 6. Routing Profile 性格比較
        if profile_comparison:
            st.markdown("### 🎭 Routing Profile 性格比較")
            
            profiles = ["conservative", "explore", "train"]
            
            # Self-Correct 比較
            sc_profiles = profile_comparison.get("self_correct", {})
            if sc_profiles:
                st.markdown("#### Self-Correct 比較（プロファイル別）")
                profile_data = []
                for profile in profiles:
                    profile_sc = sc_profiles.get(profile, {})
                    profile_data.append({
                        "プロファイル": profile,
                        "リカバリ成功率 (%)": profile_sc.get("recovery_rate", 0.0),
                        "平均リトライ": profile_sc.get("avg_retries", 0.0),
                    })
                
                if profile_data:
                    df_profile_sc = pd.DataFrame(profile_data)
                    fig_profile_sc = px.bar(
                        df_profile_sc,
                        x="プロファイル",
                        y="リカバリ成功率 (%)",
                        title="プロファイル別 Self-Correct リカバリ成功率",
                        color="プロファイル",
                    )
                    st.plotly_chart(fig_profile_sc, use_container_width=True)
            
            # MiniScorer 比較
            ms_profiles = profile_comparison.get("mini_scorer", {})
            if ms_profiles:
                st.markdown("#### MiniScorer 比較（プロファイル別）")
                profile_data = []
                for profile in profiles:
                    profile_ms = ms_profiles.get(profile, {})
                    profile_data.append({
                        "プロファイル": profile,
                        "正しい選択率 (%)": profile_ms.get("correct_rate", 0.0),
                        "切り替え率 (%)": profile_ms.get("switch_rate", 0.0),
                    })
                
                if profile_data:
                    df_profile_ms = pd.DataFrame(profile_data)
                    fig_profile_ms = px.bar(
                        df_profile_ms,
                        x="プロファイル",
                        y="正しい選択率 (%)",
                        title="プロファイル別 Mini 選択率",
                        color="プロファイル",
                    )
                    st.plotly_chart(fig_profile_ms, use_container_width=True)

# タブ11: 詳細ログ
with tab11:
    st.subheader("詳細ログ")
    
    # ループ選択
    loop_ids = [loop.get("loop_id", "unknown") for loop in loops]
    selected_loop_id = st.selectbox("ループを選択", loop_ids)
    
    if selected_loop_id:
        selected_loop = next((loop for loop in loops if loop.get("loop_id") == selected_loop_id), None)
        
        if selected_loop:
            col1, col2 = st.columns(2)
            with col1:
                st.write("**ループ情報**")
                st.json({
                    "loop_id": selected_loop.get("loop_id"),
                    "task_type": selected_loop.get("task_type"),
                    "target": selected_loop.get("target"),
                    "status": selected_loop.get("status", selected_loop.get("final_status")),
                    "step_count": selected_loop.get("step_count", selected_loop.get("iterations")),
                    "duration_ms": selected_loop.get("duration_ms"),
                    "retries": selected_loop.get("retries", 0)
                })
            
            with col2:
                st.write("**ステップシーケンス**")
                step_sequence = selected_loop.get("step_sequence", [])
                if not step_sequence:
                    step_sequence = [step.get("mini", "unknown") for step in selected_loop.get("steps", [])]
                st.write(" → ".join(step_sequence))
            
            st.write("**ステップ詳細**")
            steps_df = pd.DataFrame(selected_loop.get("steps", []))
            if not steps_df.empty:
                # pattern_applied カラムがある場合は強調表示
                if "pattern_applied" in steps_df.columns:
                    # パターン適用状況を可視化
                    st.markdown("##### Pattern Application Status")
                    pattern_status = steps_df["pattern_applied"].value_counts()
                    if len(pattern_status) > 0:
                        st.write(f"✅ Pattern Applied: {pattern_status.get(True, 0)} steps")
                        st.write(f"❌ Pattern Not Applied: {pattern_status.get(False, 0)} steps")
                
                st.dataframe(steps_df, use_container_width=True)
            
            # ステップ時間チャート
            if not steps_df.empty and "duration_ms" in steps_df.columns:
                fig_steps = px.bar(
                    steps_df,
                    x="mini",
                    y="duration_ms",
                    title="ステップごとの実行時間",
                    labels={"mini": "Mini", "duration_ms": "実行時間 (ms)"},
                    color="pattern_applied" if "pattern_applied" in steps_df.columns else None,
                    color_discrete_map={True: "#28a745", False: "#dc3545"} if "pattern_applied" in steps_df.columns else None
                )
                st.plotly_chart(fig_steps, use_container_width=True)
            
            # Before/After 比較（同じタスクタイプの他のループと比較）
            same_task_loops = [loop for loop in loops if loop.get("task_type") == selected_loop.get("task_type") and loop.get("loop_id") != selected_loop.get("loop_id")]
            if same_task_loops:
                st.markdown("### 📊 Before/After 比較")
                st.markdown(f"同じタスクタイプ (`{selected_loop.get('task_type')}`) の他のループと比較")
                
                comparison_data = []
                for loop in same_task_loops[:5]:  # 最大5つまで
                    steps = loop.get("steps", [])
                    pattern_applied_count = sum(1 for step in steps if step.get("pattern_applied", False))
                    pattern_usage_rate = (pattern_applied_count / len(steps)) * 100 if steps else 0
                    
                    comparison_data.append({
                        "Loop ID": loop.get("loop_id", "unknown")[:16] + "...",
                        "Step Count": len(steps),
                        "Duration (ms)": loop.get("duration_ms", 0),
                        "Pattern Usage (%)": pattern_usage_rate,
                        "Status": loop.get("status", loop.get("final_status", "unknown"))
                    })
                
                # 現在のループも追加
                current_steps = selected_loop.get("steps", [])
                current_pattern_applied = sum(1 for step in current_steps if step.get("pattern_applied", False))
                current_pattern_usage = (current_pattern_applied / len(current_steps)) * 100 if current_steps else 0
                
                comparison_data.append({
                    "Loop ID": "**Current**",
                    "Step Count": len(current_steps),
                    "Duration (ms)": selected_loop.get("duration_ms", 0),
                    "Pattern Usage (%)": current_pattern_usage,
                    "Status": selected_loop.get("status", selected_loop.get("final_status", "unknown"))
                })
                
                df_comparison = pd.DataFrame(comparison_data)
                st.dataframe(df_comparison, use_container_width=True)

# タブ13: ZeroToken v2通信コスト
with tab13:
    st.subheader("💬 ZeroToken v2 通信コスト分析")
    st.markdown("**Latent圧縮によるトークン削減効果を可視化**")
    
    # ZeroToken統計を抽出
    zero_token_data = []
    for loop in loops:
        metadata = loop.get("metadata", {})
        zero_token_stats = metadata.get("zero_token_stats")
        if zero_token_stats:
            task_type = loop.get("task_type", "unknown")
            routing_profile = metadata.get("routing_profile", "unknown")
            zero_token_data.append({
                "loop_id": loop.get("loop_id", "unknown"),
                "task_type": task_type,
                "routing_profile": routing_profile,
                "original_tokens": zero_token_stats.get("original_tokens", 0),
                "compressed_tokens": zero_token_stats.get("compressed_tokens", 0),
                "saving_ratio": zero_token_stats.get("saving_ratio", 0.0),
                "saved_tokens": zero_token_stats.get("saved_tokens", 0),
                "timestamp": loop.get("started_at", ""),
            })
    
    if not zero_token_data:
        st.warning("⚠️ ZeroToken v2統計データが見つかりません。`USE_ZERO_TOKEN_V2=true`でCommanderを起動し、ループを実行してください。")
    else:
        df_zt = pd.DataFrame(zero_token_data)
        
        # 全体統計
        st.markdown("### 📊 全体統計")
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            avg_saving = df_zt["saving_ratio"].mean() * 100
            st.metric("平均削減率", f"{avg_saving:.1f}%")
        with col2:
            total_original = df_zt["original_tokens"].sum()
            st.metric("総元トークン数", f"{total_original:,}")
        with col3:
            total_compressed = df_zt["compressed_tokens"].sum()
            st.metric("総圧縮トークン数", f"{total_compressed:,}")
        with col4:
            total_saved = df_zt["saved_tokens"].sum()
            st.metric("総削減トークン数", f"{total_saved:,}")
        
        st.divider()
        
        # タスクタイプ別の削減率
        st.markdown("### 📈 タスクタイプ別削減率")
        task_type_stats = df_zt.groupby("task_type").agg({
            "saving_ratio": ["mean", "std", "count"],
            "original_tokens": "mean",
            "compressed_tokens": "mean",
            "saved_tokens": "sum",
        }).round(2)
        task_type_stats.columns = ["平均削減率", "標準偏差", "実行回数", "平均元トークン", "平均圧縮トークン", "総削減トークン"]
        task_type_stats["平均削減率"] = task_type_stats["平均削減率"] * 100
        
        st.dataframe(task_type_stats, use_container_width=True)
        
        # タスクタイプ別の削減率グラフ
        task_type_avg = df_zt.groupby("task_type")["saving_ratio"].mean() * 100
        if len(task_type_avg) > 0:
            fig_task = px.bar(
                x=task_type_avg.index,
                y=task_type_avg.values,
                title="タスクタイプ別平均削減率",
                labels={"x": "タスクタイプ", "y": "削減率 (%)"},
                color=task_type_avg.values,
                color_continuous_scale="Greens"
            )
            st.plotly_chart(fig_task, use_container_width=True)
        
        st.divider()
        
        # プロファイル別の削減率（routing_profileが存在する場合）
        if "routing_profile" in df_zt.columns and df_zt["routing_profile"].notna().any():
            profile_filtered = df_zt[df_zt["routing_profile"] != "unknown"]
            if len(profile_filtered) > 0:
                st.markdown("### 🎯 ルーティングプロファイル別削減率")
                profile_stats = profile_filtered.groupby("routing_profile").agg({
                    "saving_ratio": ["mean", "count"],
                    "saved_tokens": "sum",
                }).round(2)
                profile_stats.columns = ["平均削減率", "実行回数", "総削減トークン"]
                profile_stats["平均削減率"] = profile_stats["平均削減率"] * 100
                
                st.dataframe(profile_stats, use_container_width=True)
                
                # プロファイル別の削減率グラフ
                profile_avg = profile_filtered.groupby("routing_profile")["saving_ratio"].mean() * 100
                if len(profile_avg) > 0:
                    fig_profile = px.bar(
                        x=profile_avg.index,
                        y=profile_avg.values,
                        title="ルーティングプロファイル別平均削減率",
                        labels={"x": "プロファイル", "y": "削減率 (%)"},
                        color=profile_avg.values,
                        color_continuous_scale="Blues"
                    )
                    st.plotly_chart(fig_profile, use_container_width=True)
                
                st.divider()
        
        # 時系列での削減率推移
        st.markdown("### 📅 時系列での削減率推移")
        if "timestamp" in df_zt.columns and df_zt["timestamp"].notna().any():
            try:
                df_zt["timestamp_parsed"] = pd.to_datetime(df_zt["timestamp"], errors="coerce")
                df_zt_time = df_zt[df_zt["timestamp_parsed"].notna()].copy()
                df_zt_time = df_zt_time.sort_values("timestamp_parsed")
                
                if len(df_zt_time) > 0:
                    fig_timeline = px.line(
                        df_zt_time,
                        x="timestamp_parsed",
                        y="saving_ratio",
                        color="task_type",
                        title="削減率の時系列推移",
                        labels={"timestamp_parsed": "時刻", "saving_ratio": "削減率", "task_type": "タスクタイプ"},
                    )
                    fig_timeline.update_yaxis(tickformat=".0%")
                    st.plotly_chart(fig_timeline, use_container_width=True)
            except Exception as e:
                st.warning(f"時系列データの解析に失敗しました: {e}")
        
        # 詳細データテーブル
        st.markdown("### 📋 詳細データ")
        with st.expander("全データを表示"):
            display_df = df_zt[["loop_id", "task_type", "routing_profile", "original_tokens", "compressed_tokens", "saving_ratio", "saved_tokens"]].copy()
            display_df["saving_ratio"] = display_df["saving_ratio"] * 100
            display_df.columns = ["Loop ID", "タスクタイプ", "プロファイル", "元トークン数", "圧縮トークン数", "削減率 (%)", "削減トークン数"]
            st.dataframe(display_df, use_container_width=True)

# フッター
st.divider()
st.markdown("**NoStall Zero-Token Loop Dashboard** - AIループの可視化ツール")

# タブ13: ZeroToken v2通信コスト
with tab13:
    st.subheader("💬 ZeroToken v2 通信コスト分析")
    st.markdown("**Latent圧縮によるトークン削減効果を可視化**")
    
    # ZeroToken統計を抽出
    zero_token_data = []
    for loop in loops:
        metadata = loop.get("metadata", {})
        zero_token_stats = metadata.get("zero_token_stats")
        if zero_token_stats:
            task_type = loop.get("task_type", "unknown")
            routing_profile = metadata.get("routing_profile", "unknown")
            zero_token_data.append({
                "loop_id": loop.get("loop_id", "unknown"),
                "task_type": task_type,
                "routing_profile": routing_profile,
                "original_tokens": zero_token_stats.get("original_tokens", 0),
                "compressed_tokens": zero_token_stats.get("compressed_tokens", 0),
                "saving_ratio": zero_token_stats.get("saving_ratio", 0.0),
                "saved_tokens": zero_token_stats.get("saved_tokens", 0),
                "timestamp": loop.get("started_at", ""),
            })
    
    if not zero_token_data:
        st.warning("⚠️ ZeroToken v2統計データが見つかりません。`USE_ZERO_TOKEN_V2=true`でCommanderを起動し、ループを実行してください。")
    else:
        df_zt = pd.DataFrame(zero_token_data)
        
        # 全体統計
        st.markdown("### 📊 全体統計")
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            avg_saving = df_zt["saving_ratio"].mean() * 100
            st.metric("平均削減率", f"{avg_saving:.1f}%")
        with col2:
            total_original = df_zt["original_tokens"].sum()
            st.metric("総元トークン数", f"{total_original:,}")
        with col3:
            total_compressed = df_zt["compressed_tokens"].sum()
            st.metric("総圧縮トークン数", f"{total_compressed:,}")
        with col4:
            total_saved = df_zt["saved_tokens"].sum()
            st.metric("総削減トークン数", f"{total_saved:,}")
        
        st.divider()
        
        # タスクタイプ別の削減率
        st.markdown("### 📈 タスクタイプ別削減率")
        task_type_stats = df_zt.groupby("task_type").agg({
            "saving_ratio": ["mean", "std", "count"],
            "original_tokens": "mean",
            "compressed_tokens": "mean",
            "saved_tokens": "sum",
        }).round(2)
        task_type_stats.columns = ["平均削減率", "標準偏差", "実行回数", "平均元トークン", "平均圧縮トークン", "総削減トークン"]
        task_type_stats["平均削減率"] = task_type_stats["平均削減率"] * 100
        
        st.dataframe(task_type_stats, use_container_width=True)
        
        # タスクタイプ別の削減率グラフ
        task_type_avg = df_zt.groupby("task_type")["saving_ratio"].mean() * 100
        if len(task_type_avg) > 0:
            fig_task = px.bar(
                x=task_type_avg.index,
                y=task_type_avg.values,
                title="タスクタイプ別平均削減率",
                labels={"x": "タスクタイプ", "y": "削減率 (%)"},
                color=task_type_avg.values,
                color_continuous_scale="Greens"
            )
            st.plotly_chart(fig_task, use_container_width=True)
        
        st.divider()
        
        # プロファイル別の削減率（routing_profileが存在する場合）
        if "routing_profile" in df_zt.columns and df_zt["routing_profile"].notna().any():
            profile_filtered = df_zt[df_zt["routing_profile"] != "unknown"]
            if len(profile_filtered) > 0:
                st.markdown("### 🎯 ルーティングプロファイル別削減率")
                profile_stats = profile_filtered.groupby("routing_profile").agg({
                    "saving_ratio": ["mean", "count"],
                    "saved_tokens": "sum",
                }).round(2)
                profile_stats.columns = ["平均削減率", "実行回数", "総削減トークン"]
                profile_stats["平均削減率"] = profile_stats["平均削減率"] * 100
                
                st.dataframe(profile_stats, use_container_width=True)
                
                # プロファイル別の削減率グラフ
                profile_avg = profile_filtered.groupby("routing_profile")["saving_ratio"].mean() * 100
                if len(profile_avg) > 0:
                    fig_profile = px.bar(
                        x=profile_avg.index,
                        y=profile_avg.values,
                        title="ルーティングプロファイル別平均削減率",
                        labels={"x": "プロファイル", "y": "削減率 (%)"},
                        color=profile_avg.values,
                        color_continuous_scale="Blues"
                    )
                    st.plotly_chart(fig_profile, use_container_width=True)
                
                st.divider()
        
        # 時系列での削減率推移
        st.markdown("### 📅 時系列での削減率推移")
        if "timestamp" in df_zt.columns and df_zt["timestamp"].notna().any():
            try:
                df_zt["timestamp_parsed"] = pd.to_datetime(df_zt["timestamp"], errors="coerce")
                df_zt_time = df_zt[df_zt["timestamp_parsed"].notna()].copy()
                df_zt_time = df_zt_time.sort_values("timestamp_parsed")
                
                if len(df_zt_time) > 0:
                    fig_timeline = px.line(
                        df_zt_time,
                        x="timestamp_parsed",
                        y="saving_ratio",
                        color="task_type",
                        title="削減率の時系列推移",
                        labels={"timestamp_parsed": "時刻", "saving_ratio": "削減率", "task_type": "タスクタイプ"},
                    )
                    fig_timeline.update_yaxis(tickformat=".0%")
                    st.plotly_chart(fig_timeline, use_container_width=True)
            except Exception as e:
                st.warning(f"時系列データの解析に失敗しました: {e}")
        
        # 詳細データテーブル
        st.markdown("### 📋 詳細データ")
        with st.expander("全データを表示"):
            display_df = df_zt[["loop_id", "task_type", "routing_profile", "original_tokens", "compressed_tokens", "saving_ratio", "saved_tokens"]].copy()
            display_df["saving_ratio"] = display_df["saving_ratio"] * 100
            display_df.columns = ["Loop ID", "タスクタイプ", "プロファイル", "元トークン数", "圧縮トークン数", "削減率 (%)", "削減トークン数"]
            st.dataframe(display_df, use_container_width=True)

# フッター
st.divider()
st.markdown("**NoStall Zero-Token Loop Dashboard** - AIループの可視化ツール")

logger = get_loop_logger()

# サイドバー
st.sidebar.title("📊 設定")
limit = st.sidebar.slider("表示するループ数", 10, 1000, 100)
task_type_filter = st.sidebar.selectbox(
    "タスクタイプでフィルタ",
    ["すべて", "create_mini", "fix_error", "check_code", "unknown"]
)

# ループログを取得
@st.cache_data(ttl=5)  # 5秒キャッシュ
def get_loops(limit: int):
    return logger.get_recent_loops(limit=limit)

loops = get_loops(limit=limit)

# タスクタイプでフィルタ
if task_type_filter != "すべて":
    loops = [loop for loop in loops if loop.get("task_type") == task_type_filter]

if not loops:
    st.warning("ループログが見つかりません。ループを実行してください。")
    st.stop()

# 統計情報
stats = logger.get_loop_stats()

# メトリクス表示
col1, col2, col3, col4, col5 = st.columns(5)
with col1:
    st.metric("総ループ数", stats.get("total_loops", 0))
with col2:
    st.metric("成功率", f"{stats.get('success_rate', 0.0):.1%}")
with col3:
    st.metric("平均実行時間", f"{stats.get('avg_duration_ms', 0.0):.1f}ms")
with col4:
    st.metric("平均ステップ数", f"{stats.get('avg_iterations', 0.0):.1f}")
with col5:
    # 経験値スコアを計算
    try:
        scorer = ExperienceScorer()
        total_experience = sum(
            scorer.get_task_experience(task_type).get("total_experience", 0.0)
            for task_type in set([loop.get("task_type", "unknown") for loop in loops])
        )
        st.metric("総経験値", f"{total_experience:.1f}")
    except Exception:
        st.metric("総経験値", "N/A")

st.divider()

# タブ
tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8, tab9, tab10, tab11, tab12 = st.tabs([
    "📈 概要", "🔄 ルート分析", "⏱️ パフォーマンス", "🎯 Confidence", "🧠 Pattern Map", "📊 成長曲線", "🗺️ 戦略マップ", "🏆 Mini ランキング", "🧬 Evolution Timeline", "🔥 第1波総合ビュー", "📋 詳細ログ", "🌱 OS Evolution Compare"
])

# タブ1: 概要
with tab1:
    st.subheader("ループ実行の概要")
    
    # 成功/失敗の分布
    status_counts = {}
    for loop in loops:
        status = loop.get("status", loop.get("final_status", "unknown"))
        status_counts[status] = status_counts.get(status, 0) + 1
    
    if status_counts:
        fig_status = px.pie(
            values=list(status_counts.values()),
            names=list(status_counts.keys()),
            title="ステータス分布"
        )
        st.plotly_chart(fig_status, use_container_width=True)
    
    # タスクタイプ別の統計
    if stats.get("by_task_type"):
        st.subheader("タスクタイプ別統計")
        task_data = []
        try:
            scorer = ExperienceScorer()
            for task_type, task_stats in stats.get("by_task_type", {}).items():
                experience = scorer.get_task_experience(task_type)
                task_data.append({
                    "タスクタイプ": task_type,
                    "実行回数": task_stats.get("count", 0),
                    "成功率": task_stats.get("success_rate", 0.0) * 100,
                    "経験値": f"{experience.get('total_experience', 0.0):.1f}",
                })
        except Exception:
            for task_type, task_stats in stats.get("by_task_type", {}).items():
                task_data.append({
                    "タスクタイプ": task_type,
                    "実行回数": task_stats.get("count", 0),
                    "成功率": task_stats.get("success_rate", 0.0) * 100,
                    "経験値": "N/A",
                })
        
        if task_data:
            df_tasks = pd.DataFrame(task_data)
            st.dataframe(df_tasks, use_container_width=True)
            
            # 経験値の可視化
            if "経験値" in df_tasks.columns and df_tasks["経験値"].iloc[0] != "N/A":
                try:
                    df_tasks_exp = df_tasks.copy()
                    df_tasks_exp["経験値"] = df_tasks_exp["経験値"].astype(float)
                    fig_exp = px.bar(
                        df_tasks_exp,
                        x="タスクタイプ",
                        y="経験値",
                        title="タスクタイプ別経験値",
                        color="経験値",
                        color_continuous_scale="Viridis"
                    )
                    st.plotly_chart(fig_exp, use_container_width=True)
                except Exception:
                    pass

# タブ2: ルート分析
with tab2:
    st.subheader("ルート別成功率")
    
    # ルート（ステップシーケンス）を集計
    route_stats = {}
    for loop in loops:
        route = "-".join(loop.get("step_sequence", []))
        if not route:
            # step_sequence がない場合は steps から生成
            route = "-".join([step.get("mini", "unknown") for step in loop.get("steps", [])])
        
        if route not in route_stats:
            route_stats[route] = {"total": 0, "success": 0}
        
        route_stats[route]["total"] += 1
        if loop.get("status", loop.get("final_status")) == "done":
            route_stats[route]["success"] += 1
    
    if route_stats:
        route_data = []
        for route, stats_route in route_stats.items():
            route_data.append({
                "ルート": route,
                "実行回数": stats_route["total"],
                "成功回数": stats_route["success"],
                "成功率": (stats_route["success"] / stats_route["total"]) * 100 if stats_route["total"] > 0 else 0
            })
        
        df_routes = pd.DataFrame(route_data)
        df_routes = df_routes.sort_values("実行回数", ascending=False)
        
        # バーチャート
        fig_routes = px.bar(
            df_routes.head(20),
            x="ルート",
            y="成功率",
            color="実行回数",
            title="ルート別成功率（上位20）",
            labels={"成功率": "成功率 (%)"}
        )
        fig_routes.update_xaxes(tickangle=-45)
        st.plotly_chart(fig_routes, use_container_width=True)
        
        st.dataframe(df_routes, use_container_width=True)

# タブ3: パフォーマンス
with tab3:
    st.subheader("Miniごとの平均レイテンシ")
    
    # Miniごとの実行時間を集計
    mini_times = {}
    for loop in loops:
        for step in loop.get("steps", []):
            mini = step.get("mini", "unknown")
            duration = step.get("duration_ms", 0)
            
            if duration > 0:
                if mini not in mini_times:
                    mini_times[mini] = []
                mini_times[mini].append(duration)
    
    if mini_times:
        mini_avg = {mini: sum(times) / len(times) for mini, times in mini_times.items()}
        mini_data = pd.DataFrame([
            {"Mini": mini, "平均実行時間 (ms)": avg}
            for mini, avg in sorted(mini_avg.items(), key=lambda x: x[1], reverse=True)
        ])
        
        fig_mini = px.bar(
            mini_data,
            x="Mini",
            y="平均実行時間 (ms)",
            title="Miniごとの平均実行時間",
            color="平均実行時間 (ms)",
            color_continuous_scale="Viridis"
        )
        st.plotly_chart(fig_mini, use_container_width=True)
        
        st.dataframe(mini_data, use_container_width=True)
    
    # ループごとの実行時間推移
    st.subheader("ループ実行時間の推移")
    loop_times = []
    for i, loop in enumerate(loops):
        loop_times.append({
            "ループ番号": i + 1,
            "実行時間 (ms)": loop.get("duration_ms", 0),
            "ステップ数": loop.get("step_count", loop.get("iterations", 0)),
            "ステータス": loop.get("status", loop.get("final_status", "unknown"))
        })
    
    if loop_times:
        df_times = pd.DataFrame(loop_times)
        fig_times = px.line(
            df_times,
            x="ループ番号",
            y="実行時間 (ms)",
            color="ステータス",
            title="ループ実行時間の推移",
            markers=True
        )
        st.plotly_chart(fig_times, use_container_width=True)

# タブ4: Confidence
with tab4:
    st.subheader("Confidence 推移")
    
    # 各ループの confidence 推移を可視化
    confidence_data = []
    for i, loop in enumerate(loops):
        steps = loop.get("steps", [])
        for j, step in enumerate(steps):
            confidence_data.append({
                "ループID": loop.get("loop_id", f"loop_{i}"),
                "ステップ": j + 1,
                "Mini": step.get("mini", "unknown"),
                "Confidence": step.get("confidence", 0.0)
            })
    
    if confidence_data:
        df_conf = pd.DataFrame(confidence_data)
        
        # ヒートマップ
        pivot_conf = df_conf.pivot_table(
            index="ループID",
            columns="ステップ",
            values="Confidence",
            aggfunc="mean"
        )
        
        fig_heatmap = px.imshow(
            pivot_conf,
            labels=dict(x="ステップ", y="ループID", color="Confidence"),
            title="Confidence ヒートマップ",
            color_continuous_scale="RdYlGn"
        )
        st.plotly_chart(fig_heatmap, use_container_width=True)
        
        # 平均 confidence 推移
        avg_conf_by_step = df_conf.groupby("ステップ")["Confidence"].mean()
        fig_avg_conf = px.line(
            x=avg_conf_by_step.index,
            y=avg_conf_by_step.values,
            title="ステップごとの平均 Confidence",
            labels={"x": "ステップ", "y": "平均 Confidence"}
        )
        st.plotly_chart(fig_avg_conf, use_container_width=True)

# タブ5: Pattern Map
with tab5:
    st.subheader("🧠 Good Pattern Application Map")
    st.markdown("**各ステップで Good Pattern が使われたかを可視化**")
    
    # タスクタイプでフィルタ
    task_types = list(set([loop.get("task_type", "unknown") for loop in loops]))
    selected_task_type = st.selectbox("タスクタイプを選択", ["すべて"] + task_types, key="pattern_map_task_type")
    
    filtered_loops = loops
    if selected_task_type != "すべて":
        filtered_loops = [loop for loop in loops if loop.get("task_type") == selected_task_type]
    
    if filtered_loops:
        # ループ選択
        loop_options = [f"{loop.get('loop_id', 'unknown')} - {loop.get('task_type', 'unknown')} ({loop.get('target', '')})" for loop in filtered_loops]
        selected_loop_idx = st.selectbox("ループを選択", range(len(loop_options)), format_func=lambda x: loop_options[x], key="pattern_map_loop")
        
        if selected_loop_idx is not None:
            selected_loop = filtered_loops[selected_loop_idx]
            steps = selected_loop.get("steps", [])
            
            if steps:
                # Pattern Map を表示
                st.markdown("### Pattern Application Map")
                pattern_map_data = []
                for i, step in enumerate(steps):
                    pattern_applied = step.get("pattern_applied", False)
                    pattern_hash = step.get("pattern_hash", "")
                    pattern_success_rate = step.get("pattern_success_rate", 0.0)
                    mini = step.get("mini", "unknown")
                    result = step.get("result", "unknown")
                    confidence = step.get("confidence", 0.0)
                    
                    pattern_map_data.append({
                        "Step": i + 1,
                        "Mini": mini,
                        "Pattern Applied": "✅ Yes" if pattern_applied else "❌ No",
                        "Pattern Hash": pattern_hash[:16] + "..." if pattern_hash else "N/A",
                        "Pattern Success Rate": f"{pattern_success_rate:.1%}" if pattern_applied else "N/A",
                        "Result": result,
                        "Confidence": f"{confidence:.2f}"
                    })
                
                df_pattern = pd.DataFrame(pattern_map_data)
                st.dataframe(df_pattern, use_container_width=True)
                
                # パターン適用率を計算
                pattern_applied_count = sum(1 for step in steps if step.get("pattern_applied", False))
                pattern_usage_rate = (pattern_applied_count / len(steps)) * 100 if steps else 0
                
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("パターン適用率", f"{pattern_usage_rate:.1f}%")
                with col2:
                    st.metric("パターン適用ステップ数", f"{pattern_applied_count}/{len(steps)}")
                with col3:
                    avg_pattern_success = sum(step.get("pattern_success_rate", 0.0) for step in steps if step.get("pattern_applied", False))
                    avg_pattern_success = avg_pattern_success / pattern_applied_count if pattern_applied_count > 0 else 0
                    st.metric("平均パターン成功率", f"{avg_pattern_success:.1%}")
                
                # パターン適用の可視化
                pattern_visualization = []
                for i, step in enumerate(steps):
                    pattern_visualization.append({
                        "Step": i + 1,
                        "Mini": step.get("mini", "unknown"),
                        "Pattern Applied": step.get("pattern_applied", False)
                    })
                
                df_pattern_viz = pd.DataFrame(pattern_visualization)
                fig_pattern = px.bar(
                    df_pattern_viz,
                    x="Step",
                    y="Mini",
                    color="Pattern Applied",
                    title="Pattern Application by Step",
                    color_discrete_map={True: "#28a745", False: "#dc3545"},
                    labels={"Step": "ステップ", "Mini": "Mini"}
                )
                st.plotly_chart(fig_pattern, use_container_width=True)
            else:
                st.info("このループにはステップ情報がありません。")
    else:
        st.warning("選択したタスクタイプのループが見つかりません。")

# タブ6: 成長曲線（Good Pattern Performance Chart）
with tab6:
    st.subheader("📊 Good Pattern Performance Chart")
    st.markdown("**学習前後のパフォーマンス変化を可視化**")
    
    # タスクタイプでフィルタ
    task_types_growth = list(set([loop.get("task_type", "unknown") for loop in loops]))
    selected_task_type_growth = st.selectbox("タスクタイプを選択（成長曲線）", ["すべて"] + task_types_growth, key="growth_task_type")
    
    filtered_loops_growth = loops
    if selected_task_type_growth != "すべて":
        filtered_loops_growth = [loop for loop in loops if loop.get("task_type") == selected_task_type_growth]
    
    if filtered_loops_growth:
        # ループを時系列でソート
        sorted_loops = sorted(filtered_loops_growth, key=lambda x: x.get("started_at", ""))
        
        # 成長曲線データを構築
        growth_data = []
        for i, loop in enumerate(sorted_loops):
            steps = loop.get("steps", [])
            pattern_applied_count = sum(1 for step in steps if step.get("pattern_applied", False))
            pattern_usage_rate = (pattern_applied_count / len(steps)) * 100 if steps else 0
            
            growth_data.append({
                "Run": i + 1,
                "Step Count": loop.get("step_count", loop.get("iterations", 0)),
                "Duration (ms)": loop.get("duration_ms", 0),
                "Pattern Usage Rate (%)": pattern_usage_rate,
                "Status": loop.get("status", loop.get("final_status", "unknown"))
            })
        
        if growth_data:
            df_growth = pd.DataFrame(growth_data)
            
            # ステップ数の推移
            col1, col2 = st.columns(2)
            with col1:
                fig_steps = px.line(
                    df_growth,
                    x="Run",
                    y="Step Count",
                    color="Status",
                    title="ステップ数の推移",
                    markers=True,
                    labels={"Run": "実行回数", "Step Count": "ステップ数"}
                )
                st.plotly_chart(fig_steps, use_container_width=True)
            
            with col2:
                fig_duration = px.line(
                    df_growth,
                    x="Run",
                    y="Duration (ms)",
                    color="Status",
                    title="実行時間の推移",
                    markers=True,
                    labels={"Run": "実行回数", "Duration (ms)": "実行時間 (ms)"}
                )
                st.plotly_chart(fig_duration, use_container_width=True)
            
            # パターン使用率の推移
            fig_pattern_usage = px.line(
                df_growth,
                x="Run",
                y="Pattern Usage Rate (%)",
                title="パターン使用率の推移",
                markers=True,
                labels={"Run": "実行回数", "Pattern Usage Rate (%)": "パターン使用率 (%)"}
            )
            fig_pattern_usage.add_hline(y=50, line_dash="dash", line_color="gray", annotation_text="50% ライン")
            fig_pattern_usage.add_hline(y=80, line_dash="dash", line_color="green", annotation_text="80% ライン")
            st.plotly_chart(fig_pattern_usage, use_container_width=True)
            
            # 統計情報
            if len(growth_data) >= 3:
                early_runs = growth_data[:3]
                late_runs = growth_data[-3:] if len(growth_data) >= 6 else growth_data[-len(growth_data):]
                
                early_avg_steps = sum(r["Step Count"] for r in early_runs) / len(early_runs)
                late_avg_steps = sum(r["Step Count"] for r in late_runs) / len(late_runs)
                steps_reduction = ((early_avg_steps - late_avg_steps) / early_avg_steps) * 100 if early_avg_steps > 0 else 0
                
                early_avg_duration = sum(r["Duration (ms)"] for r in early_runs) / len(early_runs)
                late_avg_duration = sum(r["Duration (ms)"] for r in late_runs) / len(late_runs)
                duration_reduction = ((early_avg_duration - late_avg_duration) / early_avg_duration) * 100 if early_avg_duration > 0 else 0
                
                early_avg_pattern = sum(r["Pattern Usage Rate (%)"] for r in early_runs) / len(early_runs)
                late_avg_pattern = sum(r["Pattern Usage Rate (%)"] for r in late_runs) / len(late_runs)
                pattern_increase = late_avg_pattern - early_avg_pattern
                
                st.markdown("### 📈 成長統計")
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("ステップ数削減", f"{steps_reduction:.1f}%", f"{early_avg_steps:.1f} → {late_avg_steps:.1f}")
                with col2:
                    st.metric("実行時間削減", f"{duration_reduction:.1f}%", f"{early_avg_duration:.1f}ms → {late_avg_duration:.1f}ms")
                with col3:
                    st.metric("パターン使用率向上", f"{pattern_increase:+.1f}%", f"{early_avg_pattern:.1f}% → {late_avg_pattern:.1f}%")
            
            st.dataframe(df_growth, use_container_width=True)
    else:
        st.warning("選択したタスクタイプのループが見つかりません。")

# タブ7: 戦略マップ
with tab7:
    st.subheader("🗺️ Strategy Map")
    st.markdown("**タスクごとの最適ルート、ルートの派生、Mini ごとの貢献度を可視化**")
    
    strategy_map = StrategyMap()
    
    # タスクタイプでフィルタ
    task_types_strategy = list(set([loop.get("task_type", "unknown") for loop in loops]))
    selected_task_type_strategy = st.selectbox("タスクタイプを選択（戦略マップ）", ["すべて"] + task_types_strategy, key="strategy_task_type")
    
    filtered_loops_strategy = loops
    if selected_task_type_strategy != "すべて":
        filtered_loops_strategy = [loop for loop in loops if loop.get("task_type") == selected_task_type_strategy]
    
    if filtered_loops_strategy:
        # 戦略グラフを構築
        strategy_graph = strategy_map.build_strategy_graph(
            filtered_loops_strategy,
            task_type=selected_task_type_strategy if selected_task_type_strategy != "すべて" else None
        )
        
        # 最適ルートを表示
        st.markdown("### 🎯 最適ルート")
        optimal_route = strategy_graph.get("optimal_route", [])
        if optimal_route:
            st.markdown(f"**{' → '.join(optimal_route)}**")
            st.info(f"このルートは {strategy_graph.get('total_loops', 0)} 回のループ実行から導出されました")
        else:
            st.warning("最適ルートが見つかりませんでした")
        
        # Mini ごとの貢献度
        st.markdown("### 📊 Mini ごとの貢献度")
        contributions = strategy_map.get_mini_contribution(filtered_loops_strategy)
        
        if contributions:
            contrib_data = []
            for contrib in contributions:
                contrib_data.append({
                    "Mini": contrib["mini"],
                    "貢献度スコア": f"{contrib['contribution_score']:.2f}",
                    "パターン使用率": f"{contrib['pattern_usage_rate']:.1f}%",
                    "平均 Confidence": f"{contrib['avg_confidence']:.2f}",
                    "成功貢献度": f"{contrib['success_contribution']:.1f}%",
                    "総ステップ数": contrib["total_steps"],
                })
            
            df_contrib = pd.DataFrame(contrib_data)
            st.dataframe(df_contrib, use_container_width=True)
            
            # 貢献度の可視化
            try:
                df_contrib_viz = df_contrib.copy()
                df_contrib_viz["貢献度スコア"] = df_contrib_viz["貢献度スコア"].astype(float)
                fig_contrib = px.bar(
                    df_contrib_viz,
                    x="Mini",
                    y="貢献度スコア",
                    title="Mini ごとの貢献度",
                    color="貢献度スコア",
                    color_continuous_scale="Viridis"
                )
                st.plotly_chart(fig_contrib, use_container_width=True)
            except Exception:
                pass
        
        # ルートの派生
        st.markdown("### 🔀 ルートの派生")
        route_variations = strategy_graph.get("route_variations", [])
        
        if route_variations:
            for i, variation in enumerate(route_variations[:5]):  # 最大5つまで
                with st.expander(f"派生ルート {i+1}"):
                    st.write(f"**ベースルート**: {' → '.join(variation['base_route'])}")
                    st.write(f"**派生ルート**: {' → '.join(variation['variation_route'])}")
                    st.write(f"**分岐ポイント**: ステップ {variation['branch_point']}")
                    st.write(f"**成功**: {'✅' if variation['success'] else '❌'}")
                    st.write(f"**ステップ数**: {variation['step_count']}")
        else:
            st.info("ルートの派生は検出されませんでした")
        
        # ノードとエッジの情報
        st.markdown("### 🔗 戦略グラフ情報")
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**ノード（Mini）数**:", len(strategy_graph.get("nodes", [])))
        with col2:
            st.write("**エッジ（遷移）数**:", len(strategy_graph.get("edges", [])))
        
        # ノード情報を表示
        nodes = strategy_graph.get("nodes", [])
        if nodes:
            nodes_data = []
            for node in nodes:
                nodes_data.append({
                    "Mini": node["id"],
                    "実行回数": node["count"],
                    "パターン使用率": f"{node['pattern_usage_rate']:.1f}%",
                    "平均 Confidence": f"{node['avg_confidence']:.2f}",
                    "貢献度スコア": f"{node['contribution_score']:.2f}",
                })
            
            df_nodes = pd.DataFrame(nodes_data)
            st.dataframe(df_nodes, use_container_width=True)
    else:
        st.warning("選択したタスクタイプのループが見つかりません。")

# タブ10: 第1波総合ビュー
with tab10:
    st.subheader("🔥 第1波総合ビュー")
    st.markdown("**Self-Correct / MiniScorer / ReActPlanner の統合パフォーマンス**")
    
    # 4分割レイアウト
    col1, col2 = st.columns(2)
    col3, col4 = st.columns(2)
    
    # 左上: Self-Correct 統計
    with col1:
        st.markdown("### 🛡️ Self-Correct 統計（壊れない度）")
        try:
            self_check_stats = {
                "total_steps": 0,
                "self_check_ok": 0,
                "self_check_retries": 0,
                "recovery_success": 0,
            }
            
            for loop in loops:
                steps = loop.get("steps", [])
                for step in steps:
                    self_check = step.get("self_check", {})
                    if self_check:
                        self_check_stats["total_steps"] += 1
                        if self_check.get("ok", True):
                            self_check_stats["self_check_ok"] += 1
                        retries = self_check.get("retries", 0)
                        self_check_stats["self_check_retries"] += retries
                        if not self_check.get("ok", True) and loop.get("status", loop.get("final_status")) == "done":
                            self_check_stats["recovery_success"] += 1
            
            if self_check_stats["total_steps"] > 0:
                recovery_rate = (self_check_stats["recovery_success"] / self_check_stats["total_steps"]) * 100
                avg_retries = self_check_stats["self_check_retries"] / self_check_stats["total_steps"]
                
                st.metric("自動リカバリ成功率", f"{recovery_rate:.1f}%")
                st.metric("平均リトライ回数", f"{avg_retries:.2f}")
                st.metric("Self-Check実行回数", self_check_stats["total_steps"])
            else:
                st.info("Self-Check データがありません。")
        except Exception as e:
            st.warning(f"Self-Check 統計の計算に失敗: {e}")
    
    # 右上: Mini ランキング（第1波後の順位変動）
    with col2:
        st.markdown("### 🎯 Mini ランキング（第1波後）")
        try:
            scorer = ExperienceScorer()
            ranking_data = scorer.get_mini_ranking(loops)
            
            if ranking_data:
                df_ranking = pd.DataFrame([
                    {
                        "順位": idx + 1,
                        "Mini": r["mini"],
                        "スコア": f"{r['score']:.1f}",
                        "パターン使用率": f"{r['pattern_usage_rate']:.1f}%",
                    }
                    for idx, r in enumerate(ranking_data[:10])
                ])
                st.dataframe(df_ranking, use_container_width=True)
            else:
                st.info("ランキングデータがありません。")
        except Exception as e:
            st.warning(f"ランキングの生成に失敗: {e}")
    
    # 左下: タスク別成功率 Before/After
    with col3:
        st.markdown("### 📊 タスク別成功率（第1波適用前後）")
        try:
            # タスクタイプごとに集計
            task_stats = defaultdict(lambda: {"before": [], "after": []})
            
            for loop in loops:
                task_type = loop.get("task_type", "unknown")
                status = loop.get("status", loop.get("final_status", "unknown"))
                success = status == "done"
                
                # 第1波適用判定（簡易版：plan情報があるかどうか）
                has_plan = "plan" in loop or any(step.get("routing") for step in loop.get("steps", []))
                
                if has_plan:
                    task_stats[task_type]["after"].append(success)
                else:
                    task_stats[task_type]["before"].append(success)
            
            comparison_data = []
            for task_type, stats in task_stats.items():
                before_success_rate = sum(stats["before"]) / len(stats["before"]) * 100 if stats["before"] else 0.0
                after_success_rate = sum(stats["after"]) / len(stats["after"]) * 100 if stats["after"] else 0.0
                
                comparison_data.append({
                    "タスクタイプ": task_type,
                    "Before": f"{before_success_rate:.1f}%",
                    "After": f"{after_success_rate:.1f}%",
                    "改善": f"{after_success_rate - before_success_rate:+.1f}%",
                })
            
            if comparison_data:
                df_comparison = pd.DataFrame(comparison_data)
                st.dataframe(df_comparison, use_container_width=True)
            else:
                st.info("比較データがありません。")
        except Exception as e:
            st.warning(f"比較データの生成に失敗: {e}")
    
    # 右下: ReAct Plan の平均ステップ数と成功率
    with col4:
        st.markdown("### 🧠 ReAct Plan 統計（計画立てる度）")
        try:
            plan_stats = {
                "total_plans": 0,
                "total_plan_steps": 0,
                "successful_plans": 0,
            }
            
            for loop in loops:
                plan = loop.get("plan", {})
                if plan:
                    plan_stats["total_plans"] += 1
                    plan_steps = plan.get("steps", [])
                    plan_stats["total_plan_steps"] += len(plan_steps)
                    
                    if loop.get("status", loop.get("final_status")) == "done":
                        plan_stats["successful_plans"] += 1
            
            if plan_stats["total_plans"] > 0:
                avg_plan_steps = plan_stats["total_plan_steps"] / plan_stats["total_plans"]
                plan_success_rate = (plan_stats["successful_plans"] / plan_stats["total_plans"]) * 100
                
                st.metric("計画生成数", plan_stats["total_plans"])
                st.metric("平均計画ステップ数", f"{avg_plan_steps:.1f}")
                st.metric("計画成功率", f"{plan_success_rate:.1f}%")
            else:
                st.info("Plan データがありません。")
        except Exception as e:
            st.warning(f"Plan 統計の計算に失敗: {e}")

# タブ12: OS Evolution Compare（進化比較）
with tab12:
    st.subheader("🌱 OS Evolution Compare")
    st.markdown("**第1波スナップショットと現行バージョンの進化を比較**")
    
    # スナップショット読み込み
    comparator = EvolutionComparator()
    snapshots = comparator.load_snapshots()
    
    if not snapshots.get("baseline"):
        st.warning("⚠️ 第1波スナップショットが見つかりません。`python save_wave1_snapshot.py` を実行してスナップショットを作成してください。")
    else:
        # 現行統計を取得
        current_stats = comparator.get_current_stats(loops)
        
        # 比較結果を計算
        comparison = comparator.compare(snapshots["baseline"], current_stats)
        
        # プロファイル比較
        profile_comparison = None
        if snapshots.get("profile_comparisons"):
            profile_comparison = comparator.compare_profiles(snapshots["profile_comparisons"])
        
        # 1. 成功率比較
        st.markdown("### 📊 成功率比較")
        col1, col2, col3 = st.columns(3)
        
        success_comp = comparison.get("success_rate", {})
        with col1:
            st.metric("ベースライン（第1波）", f"{success_comp.get('baseline', 0.0):.1f}%")
        with col2:
            st.metric("現行バージョン", f"{success_comp.get('current', 0.0):.1f}%")
        with col3:
            improvement = success_comp.get("improvement", 0.0)
            st.metric("改善率", f"{improvement:+.1f}%", delta=f"{improvement:.1f}%")
        
        # 成功率の折れ線グラフ
        if success_comp.get("baseline") is not None and success_comp.get("current") is not None:
            df_success = pd.DataFrame({
                "バージョン": ["第1波（ベースライン）", "現行"],
                "成功率 (%)": [success_comp.get("baseline", 0.0), success_comp.get("current", 0.0)],
            })
            fig_success = px.bar(
                df_success,
                x="バージョン",
                y="成功率 (%)",
                title="成功率の進化",
                color="バージョン",
                color_discrete_map={"第1波（ベースライン）": "#6c757d", "現行": "#28a745"},
            )
            st.plotly_chart(fig_success, use_container_width=True)
        
        st.divider()
        
        # 2. Self-Correct 耐久力比較
        st.markdown("### 🛡️ Self-Correct 耐久力比較")
        sc_comp = comparison.get("self_correct", {})
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("#### 自動リカバリ成功率")
            recovery = sc_comp.get("recovery_rate", {})
            df_recovery = pd.DataFrame({
                "バージョン": ["第1波", "現行"],
                "リカバリ成功率 (%)": [recovery.get("baseline", 0.0), recovery.get("current", 0.0)],
            })
            fig_recovery = px.bar(
                df_recovery,
                x="バージョン",
                y="リカバリ成功率 (%)",
                title="自動リカバリ成功率",
                color="バージョン",
            )
            st.plotly_chart(fig_recovery, use_container_width=True)
        
        with col2:
            st.markdown("#### 平均リトライ回数")
            retries = sc_comp.get("avg_retries", {})
            df_retries = pd.DataFrame({
                "バージョン": ["第1波", "現行"],
                "平均リトライ回数": [retries.get("baseline", 0.0), retries.get("current", 0.0)],
            })
            fig_retries = px.bar(
                df_retries,
                x="バージョン",
                y="平均リトライ回数",
                title="平均リトライ回数（減る方が良い）",
                color="バージョン",
            )
            st.plotly_chart(fig_retries, use_container_width=True)
        
        st.divider()
        
        # 3. Mini ランキング比較
        st.markdown("### 🎯 Mini ランキング比較")
        mini_comp = comparison.get("mini_ranking", {})
        
        rank_changes = mini_comp.get("rank_changes", [])
        if rank_changes:
            df_ranking = pd.DataFrame(rank_changes[:15])
            st.dataframe(df_ranking, use_container_width=True)
            
            # 順位変動ヒートマップ
            top_improvers = mini_comp.get("top_improvers", [])
            top_decliners = mini_comp.get("top_decliners", [])
            
            col1, col2 = st.columns(2)
            with col1:
                if top_improvers:
                    st.markdown("#### 📈 順位が上がったMini（Top 5）")
                    df_improvers = pd.DataFrame(top_improvers)
                    st.dataframe(df_improvers, use_container_width=True)
            
            with col2:
                if top_decliners:
                    st.markdown("#### 📉 順位が下がったMini（Top 5）")
                    df_decliners = pd.DataFrame(top_decliners)
                    st.dataframe(df_decliners, use_container_width=True)
        
        st.divider()
        
        # 4. ReAct Planner 精度比較
        st.markdown("### 🧠 ReAct Planner 精度比較")
        rp_comp = comparison.get("react_planner", {})
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("#### 平均計画ステップ数")
            steps = rp_comp.get("avg_plan_steps", {})
            df_steps = pd.DataFrame({
                "バージョン": ["第1波", "現行"],
                "平均ステップ数": [steps.get("baseline", 0.0), steps.get("current", 0.0)],
            })
            fig_steps = px.bar(
                df_steps,
                x="バージョン",
                y="平均ステップ数",
                title="平均計画ステップ数（減る方が良い）",
                color="バージョン",
            )
            st.plotly_chart(fig_steps, use_container_width=True)
        
        with col2:
            st.markdown("#### 計画成功率")
            success = rp_comp.get("plan_success_rate", {})
            df_plan_success = pd.DataFrame({
                "バージョン": ["第1波", "現行"],
                "計画成功率 (%)": [success.get("baseline", 0.0), success.get("current", 0.0)],
            })
            fig_plan_success = px.bar(
                df_plan_success,
                x="バージョン",
                y="計画成功率 (%)",
                title="計画成功率",
                color="バージョン",
            )
            st.plotly_chart(fig_plan_success, use_container_width=True)
        
        st.divider()
        
        # 5. Pattern Registry 進化比較
        st.markdown("### 🧠 Pattern Registry 進化比較")
        pattern_comp = comparison.get("pattern_registry", {})
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("#### Good Pattern 総数")
            pattern_count = pattern_comp.get("total_good_patterns", {})
            st.metric("ベースライン", pattern_count.get("baseline", 0))
            st.metric("現行", pattern_count.get("current", 0))
            st.metric("成長", pattern_count.get("growth", 0), delta=f"+{pattern_count.get('growth', 0)}")
        
        with col2:
            st.markdown("#### 平均パターン成功率")
            avg_success = pattern_comp.get("avg_success_rate", {})
            df_pattern_success = pd.DataFrame({
                "バージョン": ["第1波", "現行"],
                "平均成功率 (%)": [avg_success.get("baseline", 0.0), avg_success.get("current", 0.0)],
            })
            fig_pattern_success = px.bar(
                df_pattern_success,
                x="バージョン",
                y="平均成功率 (%)",
                title="平均パターン成功率",
                color="バージョン",
            )
            st.plotly_chart(fig_pattern_success, use_container_width=True)
        
        st.divider()
        
        # 6. Routing Profile 性格比較
        if profile_comparison:
            st.markdown("### 🎭 Routing Profile 性格比較")
            
            profiles = ["conservative", "explore", "train"]
            
            # Self-Correct 比較
            sc_profiles = profile_comparison.get("self_correct", {})
            if sc_profiles:
                st.markdown("#### Self-Correct 比較（プロファイル別）")
                profile_data = []
                for profile in profiles:
                    profile_sc = sc_profiles.get(profile, {})
                    profile_data.append({
                        "プロファイル": profile,
                        "リカバリ成功率 (%)": profile_sc.get("recovery_rate", 0.0),
                        "平均リトライ": profile_sc.get("avg_retries", 0.0),
                    })
                
                if profile_data:
                    df_profile_sc = pd.DataFrame(profile_data)
                    fig_profile_sc = px.bar(
                        df_profile_sc,
                        x="プロファイル",
                        y="リカバリ成功率 (%)",
                        title="プロファイル別 Self-Correct リカバリ成功率",
                        color="プロファイル",
                    )
                    st.plotly_chart(fig_profile_sc, use_container_width=True)
            
            # MiniScorer 比較
            ms_profiles = profile_comparison.get("mini_scorer", {})
            if ms_profiles:
                st.markdown("#### MiniScorer 比較（プロファイル別）")
                profile_data = []
                for profile in profiles:
                    profile_ms = ms_profiles.get(profile, {})
                    profile_data.append({
                        "プロファイル": profile,
                        "正しい選択率 (%)": profile_ms.get("correct_rate", 0.0),
                        "切り替え率 (%)": profile_ms.get("switch_rate", 0.0),
                    })
                
                if profile_data:
                    df_profile_ms = pd.DataFrame(profile_data)
                    fig_profile_ms = px.bar(
                        df_profile_ms,
                        x="プロファイル",
                        y="正しい選択率 (%)",
                        title="プロファイル別 Mini 選択率",
                        color="プロファイル",
                    )
                    st.plotly_chart(fig_profile_ms, use_container_width=True)

# タブ11: 詳細ログ
with tab11:
    st.subheader("詳細ログ")
    
    # ループ選択
    loop_ids = [loop.get("loop_id", "unknown") for loop in loops]
    selected_loop_id = st.selectbox("ループを選択", loop_ids)
    
    if selected_loop_id:
        selected_loop = next((loop for loop in loops if loop.get("loop_id") == selected_loop_id), None)
        
        if selected_loop:
            col1, col2 = st.columns(2)
            with col1:
                st.write("**ループ情報**")
                st.json({
                    "loop_id": selected_loop.get("loop_id"),
                    "task_type": selected_loop.get("task_type"),
                    "target": selected_loop.get("target"),
                    "status": selected_loop.get("status", selected_loop.get("final_status")),
                    "step_count": selected_loop.get("step_count", selected_loop.get("iterations")),
                    "duration_ms": selected_loop.get("duration_ms"),
                    "retries": selected_loop.get("retries", 0)
                })
            
            with col2:
                st.write("**ステップシーケンス**")
                step_sequence = selected_loop.get("step_sequence", [])
                if not step_sequence:
                    step_sequence = [step.get("mini", "unknown") for step in selected_loop.get("steps", [])]
                st.write(" → ".join(step_sequence))
            
            st.write("**ステップ詳細**")
            steps_df = pd.DataFrame(selected_loop.get("steps", []))
            if not steps_df.empty:
                # pattern_applied カラムがある場合は強調表示
                if "pattern_applied" in steps_df.columns:
                    # パターン適用状況を可視化
                    st.markdown("##### Pattern Application Status")
                    pattern_status = steps_df["pattern_applied"].value_counts()
                    if len(pattern_status) > 0:
                        st.write(f"✅ Pattern Applied: {pattern_status.get(True, 0)} steps")
                        st.write(f"❌ Pattern Not Applied: {pattern_status.get(False, 0)} steps")
                
                st.dataframe(steps_df, use_container_width=True)
            
            # ステップ時間チャート
            if not steps_df.empty and "duration_ms" in steps_df.columns:
                fig_steps = px.bar(
                    steps_df,
                    x="mini",
                    y="duration_ms",
                    title="ステップごとの実行時間",
                    labels={"mini": "Mini", "duration_ms": "実行時間 (ms)"},
                    color="pattern_applied" if "pattern_applied" in steps_df.columns else None,
                    color_discrete_map={True: "#28a745", False: "#dc3545"} if "pattern_applied" in steps_df.columns else None
                )
                st.plotly_chart(fig_steps, use_container_width=True)
            
            # Before/After 比較（同じタスクタイプの他のループと比較）
            same_task_loops = [loop for loop in loops if loop.get("task_type") == selected_loop.get("task_type") and loop.get("loop_id") != selected_loop.get("loop_id")]
            if same_task_loops:
                st.markdown("### 📊 Before/After 比較")
                st.markdown(f"同じタスクタイプ (`{selected_loop.get('task_type')}`) の他のループと比較")
                
                comparison_data = []
                for loop in same_task_loops[:5]:  # 最大5つまで
                    steps = loop.get("steps", [])
                    pattern_applied_count = sum(1 for step in steps if step.get("pattern_applied", False))
                    pattern_usage_rate = (pattern_applied_count / len(steps)) * 100 if steps else 0
                    
                    comparison_data.append({
                        "Loop ID": loop.get("loop_id", "unknown")[:16] + "...",
                        "Step Count": len(steps),
                        "Duration (ms)": loop.get("duration_ms", 0),
                        "Pattern Usage (%)": pattern_usage_rate,
                        "Status": loop.get("status", loop.get("final_status", "unknown"))
                    })
                
                # 現在のループも追加
                current_steps = selected_loop.get("steps", [])
                current_pattern_applied = sum(1 for step in current_steps if step.get("pattern_applied", False))
                current_pattern_usage = (current_pattern_applied / len(current_steps)) * 100 if current_steps else 0
                
                comparison_data.append({
                    "Loop ID": "**Current**",
                    "Step Count": len(current_steps),
                    "Duration (ms)": selected_loop.get("duration_ms", 0),
                    "Pattern Usage (%)": current_pattern_usage,
                    "Status": selected_loop.get("status", selected_loop.get("final_status", "unknown"))
                })
                
                df_comparison = pd.DataFrame(comparison_data)
                st.dataframe(df_comparison, use_container_width=True)

# フッター
st.divider()
st.markdown("**NoStall Zero-Token Loop Dashboard** - AIループの可視化ツール")
