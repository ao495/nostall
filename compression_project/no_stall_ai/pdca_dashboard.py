"""
pdca_dashboard.py
PDCAログの可視化ダッシュボード

Streamlitを使用してインタラクティブなダッシュボードを提供
"""
import streamlit as st
import pandas as pd
import json
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime
from collections import defaultdict
import sys
from pathlib import Path

# no_stallモジュールのパスを追加
sys.path.insert(0, str(Path(__file__).parent))

try:
    from no_stall.pdca_timeseries import TimeSeriesAnalyzer
    TIMESERIES_AVAILABLE = True
except ImportError:
    TIMESERIES_AVAILABLE = False
    st.warning("TimeSeriesAnalyzer not available")

try:
    from no_stall.pattern_registry import PatternRegistry
    PATTERN_REGISTRY_AVAILABLE = True
except ImportError:
    PATTERN_REGISTRY_AVAILABLE = False
    st.warning("PatternRegistry not available")

# ページ設定
st.set_page_config(
    page_title="NoStall PDCA Dashboard",
    page_icon="📊",
    layout="wide"
)

st.title("📊 NoStall PDCA Dashboard")
st.markdown("---")

# ログファイルのパス
EXECUTION_LOG = Path("logs/pdca/execution.jsonl")
EVALUATION_LOG = Path("logs/pdca/evaluation.jsonl")
IMPROVEMENT_LOG = Path("logs/pdca/improvement.jsonl")
COMMANDER_STATS = Path("no_stall/config/commander_stats.json")

@st.cache_data
def load_logs(log_path: Path) -> List[Dict[str, Any]]:
    """JSONLログを読み込む"""
    if not log_path.exists():
        return []
    
    logs = []
    for line in log_path.read_text(encoding="utf-8").strip().split("\n"):
        if line.strip():
            try:
                log = json.loads(line)
                logs.append(log)
            except:
                pass
    return logs

@st.cache_data
def load_pattern_registry() -> Dict[str, Any]:
    """Pattern Registryを読み込む"""
    registry_path = Path("pattern_registry.json")
    if not registry_path.exists():
        return {}
    
    try:
        return json.loads(registry_path.read_text(encoding="utf-8"))
    except:
        return {}

@st.cache_data
def load_commander_stats() -> Dict[str, Any]:
    """Commander統計を読み込む"""
    if not COMMANDER_STATS.exists():
        return {}
    
    try:
        return json.loads(COMMANDER_STATS.read_text(encoding="utf-8"))
    except:
        return {}

def create_elo_timeline(execution_logs: List[Dict], improvement_logs: List[Dict], commander_stats: Dict) -> go.Figure:
    """Commander別ELO推移を描画"""
    # Commander別のELO推移を計算
    elo_history = defaultdict(list)
    timestamps = defaultdict(list)
    
    # 初期ELOを取得
    initial_elos = {}
    for commander, stats in commander_stats.items():
        initial_elos[commander] = stats.get('elo_rating', 1000.0)
    
    # ImprovementログからELO調整を追跡
    current_elos = initial_elos.copy()
    
    for log in sorted(improvement_logs, key=lambda x: x.get('timestamp', '')):
        commander = log.get('commander_id', 'unknown')
        actions = log.get('actions', [])
        timestamp = log.get('timestamp', '')
        
        for action in actions:
            if action.get('type') == 'elo_adjustment':
                adjustment = action.get('adjustment', 0.0)
                old_elo = action.get('old_elo', current_elos.get(commander, 1000.0))
                new_elo = action.get('new_elo', old_elo + adjustment)
                
                current_elos[commander] = new_elo
                elo_history[commander].append(new_elo)
                timestamps[commander].append(timestamp)
    
    # グラフ作成
    fig = go.Figure()
    
    colors = {'A': '#1f77b4', 'B': '#ff7f0e', 'C': '#2ca02c'}
    personalities = {'A': 'Stability', 'B': 'Aggressive', 'C': 'Research'}
    
    for commander in sorted(elo_history.keys()):
        if timestamps[commander]:
            fig.add_trace(go.Scatter(
                x=timestamps[commander],
                y=elo_history[commander],
                mode='lines+markers',
                name=f"Commander {commander} ({personalities.get(commander, 'Unknown')})",
                line=dict(color=colors.get(commander, '#888888'), width=2),
                marker=dict(size=6)
            ))
    
    fig.update_layout(
        title="Commander別ELO推移",
        xaxis_title="時間",
        yaxis_title="ELO Rating",
        hovermode='x unified',
        height=400
    )
    
    return fig

def create_residual_histogram(execution_logs: List[Dict]) -> go.Figure:
    """残差ヒストグラムを描画"""
    residuals = [log.get('residual', 0.0) for log in execution_logs if log.get('residual') is not None]
    
    if not residuals:
        return go.Figure()
    
    fig = go.Figure(data=[go.Histogram(
        x=residuals,
        nbinsx=20,
        marker_color='#1f77b4',
        opacity=0.7
    )])
    
    fig.update_layout(
        title="残差（Residual）ヒストグラム",
        xaxis_title="Residual",
        yaxis_title="頻度",
        height=400
    )
    
    return fig

def create_response_quality_timeline(evaluation_logs: List[Dict]) -> go.Figure:
    """response_qualityの時系列を描画"""
    quality_counts = defaultdict(lambda: defaultdict(int))
    
    for log in sorted(evaluation_logs, key=lambda x: x.get('task_id', '')):
        timestamp = log.get('task_id', '')[:10]  # 簡易的な時系列
        quality = log.get('response_quality', 'unknown')
        quality_counts[timestamp][quality] += 1
    
    # データフレーム作成
    timestamps = sorted(quality_counts.keys())
    qualities = ['good', 'ok', 'bad', 'unknown']
    
    data = []
    for ts in timestamps:
        for q in qualities:
            data.append({
                'timestamp': ts,
                'quality': q,
                'count': quality_counts[ts].get(q, 0)
            })
    
    df = pd.DataFrame(data)
    
    if df.empty:
        return go.Figure()
    
    fig = px.bar(
        df,
        x='timestamp',
        y='count',
        color='quality',
        title="Response Quality 時系列",
        labels={'count': '件数', 'timestamp': '時間', 'quality': '品質'},
        color_discrete_map={'good': '#2ca02c', 'ok': '#ff7f0e', 'bad': '#d62728', 'unknown': '#888888'}
    )
    
    fig.update_layout(height=400)
    
    return fig

def create_mini_adoption_rate(execution_logs: List[Dict]) -> go.Figure:
    """Mini採択率を描画"""
    route_counts = defaultdict(int)
    
    for log in execution_logs:
        routes = log.get('route', [])
        for route in routes:
            route_counts[route] += 1
    
    if not route_counts:
        return go.Figure()
    
    routes = list(route_counts.keys())
    counts = list(route_counts.values())
    
    fig = go.Figure(data=[go.Bar(
        x=routes,
        y=counts,
        marker_color='#1f77b4',
        text=counts,
        textposition='auto'
    )])
    
    fig.update_layout(
        title="Mini採択率",
        xaxis_title="Mini",
        yaxis_title="採択回数",
        height=400
    )
    
    return fig

def create_badpattern_heatmap(improvement_logs: List[Dict], execution_logs: List[Dict]) -> go.Figure:
    """BADPatternヒートマップを描画"""
    # CommanderとMiniの組み合わせでBADPattern発生を集計
    badpattern_data = defaultdict(int)
    
    # ImprovementログからBADPatternペナルティを抽出
    commander_mini_map = {}
    for log in execution_logs:
        commander = log.get('commander_id', 'unknown')
        routes = log.get('route', [])
        mini = routes[0] if routes else 'unknown'
        commander_mini_map[log.get('task_id', '')] = (commander, mini)
    
    for log in improvement_logs:
        commander = log.get('commander_id', 'unknown')
        actions = log.get('actions', [])
        
        for action in actions:
            if action.get('type') == 'bad_pattern_penalty':
                # 対応するExecutionログからMiniを取得
                task_id = log.get('task_id', '')
                if task_id in commander_mini_map:
                    _, mini = commander_mini_map[task_id]
                    badpattern_data[(commander, mini)] += 1
    
    if not badpattern_data:
        return go.Figure()
    
    # データフレーム作成
    commanders = sorted(set(c for c, _ in badpattern_data.keys()))
    minis = sorted(set(m for _, m in badpattern_data.keys()))
    
    z_data = []
    for commander in commanders:
        row = []
        for mini in minis:
            row.append(badpattern_data.get((commander, mini), 0))
        z_data.append(row)
    
    fig = go.Figure(data=go.Heatmap(
        z=z_data,
        x=minis,
        y=commanders,
        colorscale='Reds',
        text=z_data,
        texttemplate='%{text}',
        textfont={"size": 10}
    ))
    
    fig.update_layout(
        title="BADPattern発生ヒートマップ",
        xaxis_title="Mini",
        yaxis_title="Commander",
        height=400
    )
    
    return fig

def create_improvement_timeline(improvement_logs: List[Dict]) -> go.Figure:
    """Improvementログの発火タイミングを描画"""
    elo_adjustments = []
    
    for log in sorted(improvement_logs, key=lambda x: x.get('timestamp', '')):
        commander = log.get('commander_id', 'unknown')
        timestamp = log.get('timestamp', '')
        actions = log.get('actions', [])
        
        for action in actions:
            if action.get('type') == 'elo_adjustment':
                adjustment = action.get('adjustment', 0.0)
                elo_adjustments.append({
                    'timestamp': timestamp,
                    'commander': commander,
                    'adjustment': adjustment
                })
    
    if not elo_adjustments:
        return go.Figure()
    
    df = pd.DataFrame(elo_adjustments)
    
    colors = {'A': '#1f77b4', 'B': '#ff7f0e', 'C': '#2ca02c'}
    
    fig = go.Figure()
    
    for commander in df['commander'].unique():
        commander_data = df[df['commander'] == commander]
        fig.add_trace(go.Scatter(
            x=commander_data['timestamp'],
            y=commander_data['adjustment'],
            mode='markers',
            name=f"Commander {commander}",
            marker=dict(
                size=10,
                color=colors.get(commander, '#888888'),
                line=dict(width=1, color='white')
            )
        ))
    
    fig.update_layout(
        title="ELO調整タイミング（散布図）",
        xaxis_title="時間",
        yaxis_title="ELO調整値",
        hovermode='closest',
        height=400
    )
    
    return fig

def create_pattern_registry_view(registry: Dict[str, Any]) -> Dict[str, go.Figure]:
    """Pattern Registry可視化用のグラフを作成"""
    if not registry:
        return {}
    
    figures = {}
    
    # パターンを分類
    good_patterns = []
    bad_patterns = []
    normal_patterns = []
    
    for pattern in registry.values():
        if isinstance(pattern, dict):
            is_good = pattern.get("is_good_pattern", False)
            success_rate = pattern.get("success_rate", 0.0)
            
            if is_good:
                good_patterns.append(pattern)
            elif success_rate < 0.3:
                bad_patterns.append(pattern)
            else:
                normal_patterns.append(pattern)
    
    # 1. パターン分類（Good/BAD）の円グラフ
    if good_patterns or bad_patterns or normal_patterns:
        labels = []
        values = []
        colors = []
        
        if good_patterns:
            labels.append("GoodPattern")
            values.append(len(good_patterns))
            colors.append("#2ca02c")
        
        if bad_patterns:
            labels.append("BADPattern")
            values.append(len(bad_patterns))
            colors.append("#d62728")
        
        if normal_patterns:
            labels.append("Normal")
            values.append(len(normal_patterns))
            colors.append("#888888")
        
        if labels:
            fig = go.Figure(data=[go.Pie(
                labels=labels,
                values=values,
                hole=0.3,
                marker_colors=colors
            )])
            fig.update_layout(
                title="パターン分類（Good/BAD）",
                height=400
            )
            figures["pattern_classification"] = fig
    
    # 2. パターン成功率分布（ヒストグラム）
    if good_patterns or bad_patterns or normal_patterns:
        all_patterns = good_patterns + bad_patterns + normal_patterns
        success_rates = [p.get("success_rate", 0.0) for p in all_patterns]
        
        if success_rates:
            fig = go.Figure(data=[go.Histogram(
                x=success_rates,
                nbinsx=20,
                marker_color="#1f77b4"
            )])
            fig.update_layout(
                title="パターン成功率分布",
                xaxis_title="成功率",
                yaxis_title="パターン数",
                height=400
            )
            figures["pattern_distribution"] = fig
    
    # 3. GoodPattern一覧（テーブル形式で表示用）
    if good_patterns:
        good_data = []
        for p in good_patterns[:10]:  # 上位10件
            seq = p.get("step_sequence", [])
            seq_str = " -> ".join(seq) if isinstance(seq, list) else str(seq)
            good_data.append({
                "sequence": seq_str,
                "success_rate": p.get("success_rate", 0.0),
                "execution_count": p.get("execution_count", 0),
            })
        
        if good_data:
            df = pd.DataFrame(good_data)
            fig = go.Figure(data=[go.Table(
                header=dict(
                    values=["パターン", "成功率", "実行回数"],
                    fill_color="palegreen",
                    align="left"
                ),
                cells=dict(
                    values=[df["sequence"], df["success_rate"], df["execution_count"]],
                    fill_color="lavender",
                    align="left"
                )
            )])
            fig.update_layout(
                title="GoodPattern一覧（上位10件）",
                height=400
            )
            figures["good_patterns"] = fig
    
    # 4. BADPattern一覧（テーブル形式で表示用）
    if bad_patterns:
        bad_data = []
        for p in bad_patterns[:10]:  # 上位10件
            seq = p.get("step_sequence", [])
            seq_str = " -> ".join(seq) if isinstance(seq, list) else str(seq)
            bad_data.append({
                "sequence": seq_str,
                "success_rate": p.get("success_rate", 0.0),
                "execution_count": p.get("execution_count", 0),
            })
        
        if bad_data:
            df = pd.DataFrame(bad_data)
            fig = go.Figure(data=[go.Table(
                header=dict(
                    values=["パターン", "成功率", "実行回数"],
                    fill_color="lightcoral",
                    align="left"
                ),
                cells=dict(
                    values=[df["sequence"], df["success_rate"], df["execution_count"]],
                    fill_color="mistyrose",
                    align="left"
                )
            )])
            fig.update_layout(
                title="BADPattern一覧（上位10件）",
                height=400
            )
            figures["bad_patterns"] = fig
    
    return figures

def create_commander_skill_matrix(execution_logs: List[Dict], evaluation_logs: List[Dict]) -> go.Figure:
    """Commander × op 勝率マトリクスを描画"""
    # Commander別・op別の勝率を計算
    commander_op_stats = defaultdict(lambda: defaultdict(lambda: {"wins": 0, "total": 0}))
    
    # ExecutionとEvaluationをマッチング
    eval_by_task = {log.get("task_id"): log for log in evaluation_logs}
    
    for exec_log in execution_logs:
        task_id = exec_log.get("task_id")
        commander = exec_log.get("commander_id", "unknown")
        op = exec_log.get("op", "unknown")
        winner = exec_log.get("winner", "")
        
        eval_log = eval_by_task.get(task_id)
        if eval_log:
            score = eval_log.get("score", 0.0)
            is_win = (commander == winner) and (score > 0.5)
            
            commander_op_stats[commander][op]["total"] += 1
            if is_win:
                commander_op_stats[commander][op]["wins"] += 1
    
    # データフレーム作成
    commanders = sorted(commander_op_stats.keys())
    ops = set()
    for stats in commander_op_stats.values():
        ops.update(stats.keys())
    ops = sorted(ops)
    
    if not commanders or not ops:
        return go.Figure()
    
    z_data = []
    for commander in commanders:
        row = []
        for op in ops:
            stats = commander_op_stats[commander][op]
            win_rate = (stats["wins"] / stats["total"] * 100) if stats["total"] > 0 else 0.0
            row.append(win_rate)
        z_data.append(row)
    
    fig = go.Figure(data=go.Heatmap(
        z=z_data,
        x=ops,
        y=commanders,
        colorscale="Viridis",
        text=z_data,
        texttemplate="%{text:.1f}%",
        textfont={"size": 10}
    ))
    
    fig.update_layout(
        title="Commander × op 勝率マトリクス",
        xaxis_title="操作",
        yaxis_title="Commander",
        height=400
    )
    
    return fig

def create_trend_analysis(timeseries_analyzer: Any) -> Dict[str, go.Figure]:
    """時系列トレンド分析のグラフを作成"""
    figures = {}
    
    try:
        trends = timeseries_analyzer.analyze_trends()
        
        if not trends:
            return figures
        
        # Commander勝率推移
        if "commander_win_rates" in trends:
            win_rates = trends["commander_win_rates"]
            if win_rates:
                fig = go.Figure()
                for commander, rate in win_rates.items():
                    fig.add_trace(go.Bar(
                        x=[commander],
                        y=[rate],
                        name=f"Commander {commander}"
                    ))
                fig.update_layout(
                    title="Commander勝率（過去10件）",
                    xaxis_title="Commander",
                    yaxis_title="勝率",
                    height=300
                )
                figures["commander_win_rates"] = fig
        
        # 残差トレンド
        if "residual_trend" in trends:
            trend_value = trends["residual_trend"]
            fig = go.Figure(data=[go.Bar(
                x=["残差トレンド"],
                y=[trend_value],
                marker_color="green" if trend_value > 0 else "red"
            )])
            fig.update_layout(
                title="残差トレンド（過去10件）",
                yaxis_title="トレンド値",
                height=300
            )
            figures["residual_trend"] = fig
        
        # 連続失敗数
        if "consecutive_failures" in trends:
            failures = trends["consecutive_failures"]
            fig = go.Figure(data=[go.Bar(
                x=["連続失敗"],
                y=[failures],
                marker_color="red" if failures > 0 else "green"
            )])
            fig.update_layout(
                title="連続失敗数",
                yaxis_title="失敗数",
                height=300
            )
            figures["consecutive_failures"] = fig
        
        # Commanderトレンド
        if "commander_trends" in trends:
            commander_trends = trends["commander_trends"]
            if commander_trends:
                fig = go.Figure()
                for commander, trend in commander_trends.items():
                    fig.add_trace(go.Bar(
                        x=[commander],
                        y=[trend],
                        name=f"Commander {commander}"
                    ))
                fig.update_layout(
                    title="Commanderトレンド",
                    xaxis_title="Commander",
                    yaxis_title="トレンド値",
                    height=300
                )
                figures["commander_trends"] = fig
        
        # BADPattern連続性
        if "bad_pattern_continuity" in trends:
            continuity = trends["bad_pattern_continuity"]
            fig = go.Figure(data=[go.Bar(
                x=["BADPattern連続性"],
                y=[continuity],
                marker_color="red" if continuity > 0.5 else "green"
            )])
            fig.update_layout(
                title="BADPattern連続性",
                yaxis_title="連続性",
                height=300
            )
            figures["badpattern_continuity"] = fig
    
    except Exception as e:
        pass
    
    return figures

# メイン処理
def main():
    # サイドバー: 統計情報
    st.sidebar.title("📈 統計情報")
    
    execution_logs = load_logs(EXECUTION_LOG)
    evaluation_logs = load_logs(EVALUATION_LOG)
    improvement_logs = load_logs(IMPROVEMENT_LOG)
    commander_stats = load_commander_stats()
    
    st.sidebar.metric("Executionログ", len(execution_logs))
    st.sidebar.metric("Evaluationログ", len(evaluation_logs))
    st.sidebar.metric("Improvementログ", len(improvement_logs))
    
    # Commander統計
    if commander_stats:
        st.sidebar.markdown("### Commander ELO")
        for commander, stats in sorted(commander_stats.items()):
            elo = stats.get('elo_rating', 0.0)
            success = stats.get('success_count', 0)
            failure = stats.get('failure_count', 0)
            total = success + failure
            rate = (success / total * 100) if total > 0 else 0.0
            st.sidebar.metric(
                f"Commander {commander}",
                f"{elo:.1f}",
                f"成功率: {rate:.1f}%"
            )
    
    # メインコンテンツ
    if not execution_logs:
        st.warning("ログファイルが見つかりません。PDCAログを生成してください。")
        return
    
    # 1. Commander別ELO推移
    st.subheader("1. Commander別ELO推移")
    elo_fig = create_elo_timeline(execution_logs, improvement_logs, commander_stats)
    st.plotly_chart(elo_fig, use_container_width=True)
    
    # 2列レイアウト
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("2. 残差ヒストグラム")
        residual_fig = create_residual_histogram(execution_logs)
        st.plotly_chart(residual_fig, use_container_width=True)
    
    with col2:
        st.subheader("3. Mini採択率")
        mini_fig = create_mini_adoption_rate(execution_logs)
        st.plotly_chart(mini_fig, use_container_width=True)
    
    # 4. Response Quality時系列
    st.subheader("4. Response Quality 時系列")
    quality_fig = create_response_quality_timeline(evaluation_logs)
    st.plotly_chart(quality_fig, use_container_width=True)
    
    # 5. BADPatternヒートマップ
    st.subheader("5. BADPattern発生ヒートマップ")
    heatmap_fig = create_badpattern_heatmap(improvement_logs, execution_logs)
    st.plotly_chart(heatmap_fig, use_container_width=True)
    
    # 6. Improvementタイミング
    st.subheader("6. ELO調整タイミング（散布図）")
    improvement_fig = create_improvement_timeline(improvement_logs)
    st.plotly_chart(improvement_fig, use_container_width=True)
    
    # 7. 時系列トレンド分析（新規追加）
    st.markdown("---")
    st.subheader("7. 時系列トレンド分析（過去10件参照）")
    
    if TIMESERIES_AVAILABLE:
        try:
            timeseries_analyzer = TimeSeriesAnalyzer(window_size=10)
            trend_figures = create_trend_analysis(timeseries_analyzer)
            
            if trend_figures:
                # 2列レイアウトで表示
                col1, col2 = st.columns(2)
                
                with col1:
                    if "commander_win_rates" in trend_figures:
                        st.plotly_chart(trend_figures["commander_win_rates"], use_container_width=True)
                    if "residual_trend" in trend_figures:
                        st.plotly_chart(trend_figures["residual_trend"], use_container_width=True)
                    if "consecutive_failures" in trend_figures:
                        st.plotly_chart(trend_figures["consecutive_failures"], use_container_width=True)
                
                with col2:
                    if "commander_trends" in trend_figures:
                        st.plotly_chart(trend_figures["commander_trends"], use_container_width=True)
                    if "badpattern_continuity" in trend_figures:
                        st.plotly_chart(trend_figures["badpattern_continuity"], use_container_width=True)
            else:
                st.info("時系列トレンドデータが不足しています。ログを蓄積してください。")
        except Exception as e:
            st.error(f"時系列分析エラー: {e}")
    else:
        st.warning("TimeSeriesAnalyzerが利用できません。")
    
    # 8. Pattern Registry可視化（新規追加）
    st.markdown("---")
    st.subheader("8. Pattern Registry可視化")
    
    if PATTERN_REGISTRY_AVAILABLE:
        registry = load_pattern_registry()
        
        if registry:
            pattern_figures = create_pattern_registry_view(registry)
            
            if pattern_figures:
                # 2列レイアウト
                col1, col2 = st.columns(2)
                
                with col1:
                    if "pattern_classification" in pattern_figures:
                        st.plotly_chart(pattern_figures["pattern_classification"], use_container_width=True)
                    if "pattern_distribution" in pattern_figures:
                        st.plotly_chart(pattern_figures["pattern_distribution"], use_container_width=True)
                
                with col2:
                    if "good_patterns" in pattern_figures:
                        st.plotly_chart(pattern_figures["good_patterns"], use_container_width=True)
                    elif "bad_patterns" in pattern_figures:
                        st.plotly_chart(pattern_figures["bad_patterns"], use_container_width=True)
                
                # 全幅表示
                if "good_patterns" in pattern_figures and "bad_patterns" in pattern_figures:
                    st.plotly_chart(pattern_figures["bad_patterns"], use_container_width=True)
            else:
                st.info("パターンが登録されていません。")
        else:
            st.info("Pattern Registryファイルが見つかりません。パターンを抽出してください。")
    else:
        st.warning("PatternRegistryが利用できません。")
    
    # 9. Commander × op 勝率マトリクス
    st.markdown("---")
    st.subheader("9. Commander × op 勝率マトリクス")
    skill_matrix_fig = create_commander_skill_matrix(execution_logs, evaluation_logs)
    if skill_matrix_fig.data:
        st.plotly_chart(skill_matrix_fig, use_container_width=True)
    else:
        st.info("スキルデータが不足しています。")
    
    # 8. Pattern Registry可視化（新規追加）
    st.markdown("---")
    st.subheader("8. Pattern Registry可視化")
    
    if PATTERN_REGISTRY_AVAILABLE:
        registry = load_pattern_registry()
        
        if registry:
            pattern_figures = create_pattern_registry_view(registry)
            
            if pattern_figures:
                # 2列レイアウト
                col1, col2 = st.columns(2)
                
                with col1:
                    if "pattern_classification" in pattern_figures:
                        st.plotly_chart(pattern_figures["pattern_classification"], use_container_width=True)
                    if "pattern_distribution" in pattern_figures:
                        st.plotly_chart(pattern_figures["pattern_distribution"], use_container_width=True)
                
                with col2:
                    if "good_patterns" in pattern_figures:
                        st.plotly_chart(pattern_figures["good_patterns"], use_container_width=True)
                    elif "bad_patterns" in pattern_figures:
                        st.plotly_chart(pattern_figures["bad_patterns"], use_container_width=True)
                
                # 全幅表示
                if "good_patterns" in pattern_figures and "bad_patterns" in pattern_figures:
                    st.plotly_chart(pattern_figures["bad_patterns"], use_container_width=True)
            else:
                st.info("パターンが登録されていません。")
        else:
            st.info("Pattern Registryファイルが見つかりません。パターンを抽出してください。")
    else:
        st.warning("PatternRegistryが利用できません。")
    
    # 9. Commander × op 勝率マトリクス
    st.markdown("---")
    st.subheader("9. Commander × op 勝率マトリクス")
    skill_matrix_fig = create_commander_skill_matrix(execution_logs, evaluation_logs)
    if skill_matrix_fig.data:
        st.plotly_chart(skill_matrix_fig, use_container_width=True)
    else:
        st.info("スキルデータが不足しています。")

if __name__ == "__main__":
    main()

