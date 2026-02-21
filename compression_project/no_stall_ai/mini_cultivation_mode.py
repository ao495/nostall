"""
mini_cultivation_mode.py
Mini Cultivation Mode - Mini 育成モード

Mini を選んでタスクを与えて経験値を伸ばす育成ゲーム的 UI
"""
import streamlit as st
import requests
from typing import Dict, Any, List
from pathlib import Path
import sys

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from no_stall.experience_scorer import ExperienceScorer
from no_stall.loop_logger import LoopLogger
from no_stall.pattern_evolution_logger import PatternEvolutionLogger

st.set_page_config(
    page_title="NoStall Mini Cultivation",
    page_icon="🌱",
    layout="wide"
)

st.title("🌱 NoStall Mini Cultivation Mode")
st.markdown("**Mini を選んでタスクを与えて経験値を伸ばす育成モード**")

COMMANDER_URL = "http://127.0.0.1:8200"

# 初期化
@st.cache_resource
def get_scorer():
    return ExperienceScorer()

@st.cache_resource
def get_logger():
    return LoopLogger()

@st.cache_resource
def get_evolution_logger():
    return PatternEvolutionLogger()

scorer = get_scorer()
logger = get_logger()
evolution_logger = get_evolution_logger()

# サイドバー
st.sidebar.title("🌱 育成設定")
selected_mini = st.sidebar.selectbox(
    "育成する Mini を選択",
    ["clarify", "check", "fix", "generate", "execute"]
)

# Mini の現在の状態を取得
loops = logger.get_recent_loops(limit=1000)
mini_exp = scorer.get_mini_experience(selected_mini, loops)

# Mini 情報を表示
col1, col2, col3, col4 = st.columns(4)
with col1:
    st.metric("経験値", f"{mini_exp['total_experience']:.1f}")
with col2:
    st.metric("パターン使用率", f"{mini_exp['pattern_usage_rate']:.1f}%")
with col3:
    st.metric("平均 Confidence", f"{mini_exp['avg_confidence']:.2f}")
with col4:
    st.metric("総ステップ数", mini_exp["step_count"])

# 経験値バー
st.progress(min(mini_exp['total_experience'] / 1000, 1.0))  # 1000 を最大値として表示
st.caption(f"経験値: {mini_exp['total_experience']:.1f} / 1000")

# トレーニングメニュー
st.subheader("📋 トレーニングメニュー")
training_level = st.selectbox(
    "トレーニングレベル",
    ["Level 1: 単発タスク", "Level 2: 条件分岐タスク", "Level 3: 本番タスク"],
    help="Level 1: シンプルな単発タスク\nLevel 2: 条件分岐を含むタスク\nLevel 3: 本番レベルの複雑なタスク"
)

# レベルに応じたタスクオプション
if training_level == "Level 1: 単発タスク":
    task_options = {
        "create_mini": "Mini を作成する",
        "check_code": "コードをチェックする",
        "create_helper_script": "ヘルパースクリプトを作成する",
    }
elif training_level == "Level 2: 条件分岐タスク":
    task_options = {
        "fix_error": "エラーを修正する（条件分岐あり）",
        "create_mini_with_validation": "Mini を作成して検証する",
        "generate_and_check": "コード生成してチェックする",
    }
else:  # Level 3
    task_options = {
        "production_deploy": "本番デプロイタスク",
        "complex_refactoring": "複雑なリファクタリング",
        "multi_mini_coordination": "複数 Mini 協調タスク",
    }

selected_task = st.selectbox("タスクを選択", list(task_options.keys()), format_func=lambda x: task_options[x])

# トレーニング回数
training_count = st.number_input("トレーニング回数", min_value=1, max_value=10, value=1)

if st.button("🚀 トレーニング開始"):
    progress_bar = st.progress(0)
    status_text = st.empty()
    results = []
    
    initial_exp = mini_exp['total_experience']
    
    for i in range(training_count):
        status_text.text(f"トレーニング {i+1}/{training_count} 実行中...")
        progress_bar.progress((i + 1) / training_count)
        
        request = {
            "op": "clarify",
            "intent": selected_task,
            "args": {
                "text": f"{task_options[selected_task]}",
                "mini": selected_mini,
            },
            "mode": "zero_token"
        }
        
        try:
            response = requests.post(
                f"{COMMANDER_URL}/zero_token/loop",
                json=request,
                params={"max_iterations": 10},
                timeout=60
            )
            response.raise_for_status()
            result = response.json()
            
            results.append({
                "iteration": i + 1,
                "status": result.get('final_status', 'unknown'),
                "duration": result.get('duration_ms', 0),
            })
            
            # 少し待機（API レート制限対策）
            import time
            time.sleep(1)
        except Exception as e:
            results.append({
                "iteration": i + 1,
                "status": "error",
                "error": str(e),
            })
    
    status_text.text("トレーニング完了！")
    
    # 結果表示
    st.subheader("📊 トレーニング結果")
    df_results = pd.DataFrame(results)
    st.dataframe(df_results, use_container_width=True)
    
    # 経験値の変化を確認
    new_mini_exp = scorer.get_mini_experience(selected_mini, logger.get_recent_loops(limit=1000))
    exp_gain = new_mini_exp['total_experience'] - initial_exp
    
    if exp_gain > 0:
        st.balloons()
        st.success(f"🎉 経験値 +{exp_gain:.1f} 獲得！")
        st.metric("経験値", f"{initial_exp:.1f} → {new_mini_exp['total_experience']:.1f}", f"+{exp_gain:.1f}")
    
    # 前後比較
    st.subheader("📈 前後比較")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("パターン使用率", f"{mini_exp['pattern_usage_rate']:.1f}%", f"{new_mini_exp['pattern_usage_rate'] - mini_exp['pattern_usage_rate']:.1f}%")
    with col2:
        st.metric("平均 Confidence", f"{mini_exp['avg_confidence']:.2f}", f"{new_mini_exp['avg_confidence'] - mini_exp['avg_confidence']:.2f}")
    with col3:
        st.metric("総ステップ数", mini_exp["step_count"], new_mini_exp["step_count"] - mini_exp["step_count"])
    
    # ページをリロードして最新状態を表示
    if st.button("🔄 最新状態を表示"):
        st.rerun()

# 成長履歴
st.subheader("📈 成長履歴")
try:
    timeline = evolution_logger.get_evolution_timeline(limit=100)
    mini_events = [e for e in timeline if e.get("mini_name", "").lower() == selected_mini.lower()]
    
    if mini_events:
        for event in mini_events[-10:]:  # 最新10件
            event_type = event.get("event_type", "unknown")
            timestamp = event.get("timestamp", "")[:19]
            
            if event_type == "mini_milestone":
                st.info(f"🏆 {timestamp}: {event.get('achievement', 'unknown')} (経験値: {event.get('experience_threshold', 0.0):.1f})")
    else:
        st.info("まだ成長履歴がありません。タスクを実行して経験値を獲得しましょう！")
except Exception as e:
    st.warning(f"成長履歴の読み込みに失敗: {e}")

# パターン習得状況
st.subheader("🎯 習得パターン")
try:
    from no_stall.pattern_registry import PatternRegistry
    registry = PatternRegistry()
    good_patterns = registry.get_good_patterns()
    
    # この Mini が使われているパターンを検索
    mini_patterns = []
    for pattern in good_patterns:
        step_sequence = pattern.get("step_sequence", [])
        if selected_mini.lower() in [s.lower() for s in step_sequence]:
            mini_patterns.append(pattern)
    
    if mini_patterns:
        for pattern in mini_patterns[:5]:  # 最大5つ
            with st.expander(f"パターン: {' → '.join(pattern.get('step_sequence', []))}"):
                st.write(f"成功率: {pattern.get('success_rate', 0.0):.1%}")
                st.write(f"平均 Confidence: {pattern.get('avg_confidence', 0.0):.2f}")
                st.write(f"実行回数: {pattern.get('execution_count', 0)}")
    else:
        st.info("まだ習得パターンがありません。")
except Exception as e:
    st.warning(f"パターン情報の読み込みに失敗: {e}")

