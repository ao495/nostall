"""calibration_dashboard.py - Dynamic Threshold Dashboard

ExecutionMiniの校正プロファイル履歴を可視化するStreamlitダッシュボード
"""

import json
import streamlit as st
from pathlib import Path
import pandas as pd
from datetime import datetime
import sys

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[2]  # compression_projectまで
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

st.set_page_config(page_title="Dynamic Threshold Dashboard", layout="wide")

st.title("🧠 Self-Calibrating Mode Dashboard")
st.caption("ExecutionMini の校正プロファイル履歴を可視化します。")

# パス設定
CALIBRATION_HISTORY_PATH = (
    BASE / "no_stall_ai" / "no_stall" / "minis" / "meta_audit_mini" / "calibration_history.jsonl"
)
CALIBRATION_PATH = (
    BASE / "no_stall_ai" / "no_stall" / "minis" / "meta_audit_mini" / "calibration_profile.json"
)


def load_history():
    """校正履歴を読み込む"""
    if not CALIBRATION_HISTORY_PATH.exists():
        return pd.DataFrame()
    
    try:
        lines = [
            json.loads(line)
            for line in CALIBRATION_HISTORY_PATH.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if not lines:
            return pd.DataFrame()
        
        df = pd.DataFrame(lines)
        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            df = df.sort_values("timestamp")
        return df
    except Exception as e:
        st.error(f"履歴読み込みエラー: {e}")
        return pd.DataFrame()


def load_current_profile():
    """現在の校正プロファイルを読み込む"""
    if not CALIBRATION_PATH.exists():
        return None
    
    try:
        data = json.loads(CALIBRATION_PATH.read_text(encoding="utf-8"))
        return data
    except Exception:
        return None


# データ読み込み
df = load_history()
current_profile = load_current_profile()

# サイドバー
with st.sidebar:
    st.header("📊 情報")
    if current_profile:
        st.metric(
            "現在の最適閾値",
            f"{current_profile.get('optimal_threshold', 70.0):.1f}"
        )
        st.metric(
            "平均成功率",
            f"{current_profile.get('avg_success_rate', 0.0):.1f}%"
        )
        if "timestamp" in current_profile:
            st.caption(f"更新: {current_profile['timestamp']}")
    else:
        st.info("校正プロファイルがまだありません")
    
    st.divider()
    
    # EMA α（学習率）スライダー
    st.header("🧠 EMA α（学習率）")
    current_alpha = current_profile.get("ema_alpha", 0.3) if current_profile else 0.3
    auto_alpha = current_profile.get("auto_alpha", True) if current_profile else True
    std_dev = current_profile.get("success_rate_std_dev", 0.0) if current_profile else 0.0
    
    # 現在のα値表示（Autoマーク付き）
    alpha_display = f"{current_alpha:.2f}"
    if auto_alpha:
        alpha_display += " 🤖 (Auto)"
    else:
        alpha_display += " ✋ (Manual)"
    st.write(f"**現在のα値: {alpha_display}**")
    
    # 成功率標準偏差の表示
    if std_dev > 0:
        st.metric("成功率標準偏差", f"±{std_dev:.1f}%")
        
        # 安定度の判定
        if std_dev < 5:
            stability = "🟢 安定"
        elif std_dev < 10:
            stability = "🟡 普通"
        else:
            stability = "🔴 不安定"
        st.caption(f"安定度: {stability}")
    
    alpha = st.slider(
        "EMA α (学習率)",
        min_value=0.1,
        max_value=0.9,
        value=float(current_alpha),
        step=0.05,
        help="新しい値をどのくらい重視するか。低いほど安定、高いほど敏感になります。"
    )
    
    # モード説明
    st.markdown("""
    **🧠 モード説明：**
    - **低α (0.1-0.3)**: 安定・ゆるやか（熟成型）
    - **中α (0.3-0.5)**: バランス型
    - **高α (0.5-0.9)**: 敏感・即応型（俊敏型）
    """)
    
    # 自動調整モードの切り替え
    use_auto = st.checkbox("🤖 自動調整モード", value=auto_alpha)
    
    if use_auto:
        st.info("自動調整モード: 成功率の安定度に応じてαが自動調整されます。")
    else:
        st.info("手動モード: スライダーで指定したα値が使用されます。")
    
    # α変更ボタン
    if not use_auto and abs(alpha - current_alpha) > 0.01:  # 手動モードで変更があった場合
        if st.button("💾 α値を保存（手動）", type="primary"):
            try:
                import requests
                response = requests.post(
                    "http://127.0.0.1:8200/commander/audit/save_calibration",
                    json={"alpha": alpha},
                    timeout=10
                )
                if response.status_code == 200:
                    st.success(f"EMA α を {alpha:.2f} に更新しました！")
                    st.toast(f"EMA α を {alpha:.2f} に更新しました！", icon="✅")
                    st.rerun()
                else:
                    st.error(f"保存に失敗しました: {response.status_code}")
            except Exception as e:
                st.error(f"エラー: {e}")
    elif use_auto and not auto_alpha:  # 自動モードに切り替える場合
        if st.button("🤖 自動調整モードに切り替え", type="primary"):
            try:
                import requests
                response = requests.post(
                    "http://127.0.0.1:8200/commander/audit/save_calibration",
                    json={},  # alphaを指定しない = 自動モード
                    timeout=10
                )
                if response.status_code == 200:
                    st.success("自動調整モードに切り替えました！")
                    st.toast("自動調整モードに切り替えました！", icon="🤖")
                    st.rerun()
                else:
                    st.error(f"保存に失敗しました: {response.status_code}")
            except Exception as e:
                st.error(f"エラー: {e}")
    
    st.divider()
    
    # ================================
    # 🔧 プリセットモードセクション
    # ================================
    st.header("🎚 プリセットモード（性格スイッチ）")
    
    preset_modes = {
        "🧊 安定型": {"alpha": 0.2, "auto": False, "desc": "安定・ゆるやか（熟成型）"},
        "⚖️ バランス型": {"alpha": 0.4, "auto": True, "desc": "標準的な挙動（デフォルト）"},
        "🔥 俊敏型": {"alpha": 0.7, "auto": False, "desc": "敏感・即応型（俊敏型）"}
    }
    
    selected_mode = st.radio(
        "プリセットモードを選択：",
        list(preset_modes.keys()),
        help="NoStallの反応モードを切り替えます。"
    )
    
    mode = preset_modes[selected_mode]
    st.write(f"**選択中モード:** {selected_mode} — {mode['desc']}")
    
    # 現在のモードと比較
    if current_profile:
        current_alpha = current_profile.get("ema_alpha", 0.3)
        current_auto = current_profile.get("auto_alpha", True)
        if abs(current_alpha - mode["alpha"]) < 0.01 and current_auto == mode["auto"]:
            st.success("✅ このモードが現在適用されています")
        else:
            st.info(f"現在: α={current_alpha:.2f}, Auto={current_auto} → 適用後: α={mode['alpha']:.2f}, Auto={mode['auto']}")
    
    if st.button("🚀 モードを適用", type="primary"):
        try:
            import requests
            payload = {"alpha": mode["alpha"]}
            if not mode["auto"]:
                payload["manual"] = True  # Auto切り替え制御用
            
            response = requests.post(
                "http://127.0.0.1:8200/commander/audit/save_calibration",
                json=payload,
                timeout=10
            )
            if response.status_code == 200:
                st.success(f"{selected_mode} に切り替えました！（α={mode['alpha']:.2f}）")
                st.toast(f"{selected_mode} に切り替えました！", icon="⚡")
                st.rerun()
            else:
                st.error(f"保存に失敗しました: {response.status_code}")
        except Exception as e:
            st.error(f"エラー: {e}")
    
    st.divider()
    
    if st.button("🔄 データを再読み込み"):
        st.rerun()

# メインコンテンツ
if not df.empty:
    # 統計サマリー
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("総記録数", len(df))
    
    with col2:
        if "avg_success_rate" in df.columns:
            avg_success = df["avg_success_rate"].mean()
            st.metric("平均成功率（全体）", f"{avg_success:.1f}%")
        else:
            st.metric("平均成功率（全体）", "N/A")
    
    with col3:
        if "optimal_threshold" in df.columns:
            avg_threshold = df["optimal_threshold"].mean()
            st.metric("平均閾値（全体）", f"{avg_threshold:.1f}")
        else:
            st.metric("平均閾値（全体）", "N/A")
    
    with col4:
        if "timestamp" in df.columns and len(df) > 1:
            first = df["timestamp"].iloc[0]
            last = df["timestamp"].iloc[-1]
            days = (last - first).days
            st.metric("記録期間", f"{days}日")
        else:
            st.metric("記録期間", "N/A")
    
    st.divider()
    
    # グラフ表示（Raw vs Smoothed比較）
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📈 平均成功率の推移")
        if "timestamp" in df.columns and "avg_success_rate" in df.columns:
            chart_data = df.set_index("timestamp")
            
            # Raw値とSmoothed値を両方表示
            if "raw_success_rate" in df.columns:
                chart_data = chart_data[["avg_success_rate", "raw_success_rate"]]
                chart_data.columns = ["Smoothed (EMA)", "Raw"]
            else:
                chart_data = chart_data[["avg_success_rate"]]
                chart_data.columns = ["Smoothed (EMA)"]
            
            st.line_chart(chart_data, height=300)
            
            # 統計情報
            st.caption(f"最小: {df['avg_success_rate'].min():.1f}% | "
                      f"最大: {df['avg_success_rate'].max():.1f}% | "
                      f"平均: {df['avg_success_rate'].mean():.1f}%")
            
            # Raw値の統計も表示（存在する場合）
            if "raw_success_rate" in df.columns:
                st.caption(f"Raw値 - 最小: {df['raw_success_rate'].min():.1f}% | "
                          f"最大: {df['raw_success_rate'].max():.1f}% | "
                          f"平均: {df['raw_success_rate'].mean():.1f}%")
        else:
            st.info("データが不足しています")
    
    with col2:
        # α値の表示（Autoマーク付き）
        current_alpha = current_profile.get("ema_alpha", 0.3) if current_profile else 0.3
        auto_alpha = current_profile.get("auto_alpha", True) if current_profile else True
        alpha_label = f"α = {current_alpha:.2f}"
        if auto_alpha:
            alpha_label += " 🤖 (Auto)"
        st.subheader(f"🎯 最適閾値の推移 ({alpha_label})")
        if "timestamp" in df.columns and "optimal_threshold" in df.columns:
            chart_data = df.set_index("timestamp")
            
            # Raw値とSmoothed値を両方表示
            if "raw_threshold" in df.columns:
                chart_data = chart_data[["optimal_threshold", "raw_threshold"]]
                chart_data.columns = ["Smoothed (EMA)", "Raw"]
            else:
                chart_data = chart_data[["optimal_threshold"]]
                chart_data.columns = ["Smoothed (EMA)"]
            
            st.line_chart(chart_data, height=300)
            
            # 統計情報
            st.caption(f"最小: {df['optimal_threshold'].min():.1f} | "
                      f"最大: {df['optimal_threshold'].max():.1f} | "
                      f"平均: {df['optimal_threshold'].mean():.1f}")
            
            # Raw値の統計も表示（存在する場合）
            if "raw_threshold" in df.columns:
                st.caption(f"Raw値 - 最小: {df['raw_threshold'].min():.1f} | "
                          f"最大: {df['raw_threshold'].max():.1f} | "
                          f"平均: {df['raw_threshold'].mean():.1f}")
        else:
            st.info("データが不足しています")
    
    st.divider()
    
    # EMA効果の可視化
    if "raw_success_rate" in df.columns and "avg_success_rate" in df.columns:
        st.subheader("📊 EMAスムージング効果（成功率）")
        col1, col2 = st.columns(2)
        
        with col1:
            # Raw値の変動幅
            raw_std = df["raw_success_rate"].std()
            st.metric("Raw値の標準偏差", f"{raw_std:.2f}%")
        
        with col2:
            # Smoothed値の変動幅
            smoothed_std = df["avg_success_rate"].std()
            st.metric("Smoothed値の標準偏差", f"{smoothed_std:.2f}%")
        
        # 変動幅の比較
        if raw_std > 0:
            stability_improvement = ((raw_std - smoothed_std) / raw_std) * 100
            st.metric("安定性向上率", f"{stability_improvement:.1f}%")
    
    st.divider()
    
    # 成功率と閾値の相関
    st.subheader("🔗 成功率と閾値の相関")
    if "avg_success_rate" in df.columns and "optimal_threshold" in df.columns:
        correlation = df["avg_success_rate"].corr(df["optimal_threshold"])
        st.metric("相関係数（Smoothed）", f"{correlation:.3f}")
        
        # Raw値の相関も表示（存在する場合）
        if "raw_success_rate" in df.columns and "raw_threshold" in df.columns:
            raw_correlation = df["raw_success_rate"].corr(df["raw_threshold"])
            st.metric("相関係数（Raw）", f"{raw_correlation:.3f}")
        
        # 散布図（Smoothed）
        scatter_data = df[["avg_success_rate", "optimal_threshold"]]
        st.scatter_chart(scatter_data, x="avg_success_rate", y="optimal_threshold", height=300)
        
        # Raw値の散布図も表示（存在する場合）
        if "raw_success_rate" in df.columns and "raw_threshold" in df.columns:
            st.subheader("🔗 成功率と閾値の相関（Raw値）")
            raw_scatter_data = df[["raw_success_rate", "raw_threshold"]]
            st.scatter_chart(raw_scatter_data, x="raw_success_rate", y="raw_threshold", height=300)
    
    st.divider()
    
    # 最新の校正データ
    st.subheader("📊 最新の校正データ")
    if "timestamp" in df.columns:
        latest = df.iloc[-1].to_dict()
        st.json(latest)
        st.caption(f"更新日時: {latest.get('timestamp', 'N/A')}")
    else:
        st.info("タイムスタンプデータがありません")
    
    st.divider()
    
    # α履歴グラフ
    if "ema_alpha" in df.columns and "timestamp" in df.columns:
        st.subheader("📈 EMA α履歴の推移")
        
        # α値の統計情報
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("平均α", f"{df['ema_alpha'].mean():.2f}")
        with col2:
            st.metric("最小α", f"{df['ema_alpha'].min():.2f}")
        with col3:
            st.metric("最大α", f"{df['ema_alpha'].max():.2f}")
        with col4:
            st.metric("標準偏差", f"{df['ema_alpha'].std():.2f}")
        
        # 時系列グラフ
        chart_data = df.set_index("timestamp")[["ema_alpha"]]
        st.line_chart(chart_data, height=300)
        
        # モード区分の表示（Auto/Manual）
        if "auto_alpha" in df.columns:
            auto_count = df["auto_alpha"].sum()
            manual_count = len(df) - auto_count
            st.caption(
                f"🤖 自動モード: {auto_count}回 ({auto_count/len(df)*100:.1f}%) | "
                f"✋ 手動モード: {manual_count}回 ({manual_count/len(df)*100:.1f}%)"
            )
            
            # Auto/Manualの分布を可視化
            mode_chart_data = df.set_index("timestamp")[["ema_alpha", "auto_alpha"]]
            mode_chart_data["mode"] = mode_chart_data["auto_alpha"].apply(
                lambda x: "Auto" if x else "Manual"
            )
            
            # モード別の平均α値を表示
            if auto_count > 0 and manual_count > 0:
                auto_avg = df[df["auto_alpha"]]["ema_alpha"].mean()
                manual_avg = df[~df["auto_alpha"]]["ema_alpha"].mean()
                st.caption(
                    f"🤖 自動モード平均α: {auto_avg:.2f} | "
                    f"✋ 手動モード平均α: {manual_avg:.2f}"
                )
        
        # 補足情報
        st.info("🧩 グラフは時系列でのα値の変化を表示します。自動モードでは成功率の安定度に応じて自動調整されます。")
        
        st.divider()
        
        # αと成功率の相関（二軸グラフ風）
        if "avg_success_rate" in df.columns:
            st.subheader("🔗 α値と成功率の相関")
            col1, col2 = st.columns(2)
            
            with col1:
                correlation = df["ema_alpha"].corr(df["avg_success_rate"])
                st.metric("相関係数", f"{correlation:.3f}")
                if abs(correlation) > 0.5:
                    st.caption("強い相関あり")
                elif abs(correlation) > 0.3:
                    st.caption("中程度の相関あり")
                else:
                    st.caption("弱い相関")
            
            with col2:
                # α値の変動幅
                alpha_range = df["ema_alpha"].max() - df["ema_alpha"].min()
                st.metric("α値の変動幅", f"{alpha_range:.2f}")
            
            # 散布図で相関を可視化
            scatter_data = df[["ema_alpha", "avg_success_rate"]]
            st.scatter_chart(scatter_data, x="ema_alpha", y="avg_success_rate", height=300)
            
            st.divider()
    
    st.divider()
    
    # ================================
    # 📍 モード切替・トリガー履歴の可視化
    # ================================
    st.subheader("📍 モード切替・トリガー履歴")
    
    # 履歴ファイルを解析してイベントを抽出
    events = []
    if CALIBRATION_HISTORY_PATH.exists():
        try:
            for line in CALIBRATION_HISTORY_PATH.read_text(encoding="utf-8").splitlines():
                if line.strip() and '"event":' in line:
                    try:
                        data = json.loads(line)
                        if "event" in data:
                            events.append(data["event"])
                    except json.JSONDecodeError:
                        continue
        except Exception as e:
            st.warning(f"イベント履歴の読み込みエラー: {e}")
    
    if events:
        ev_df = pd.DataFrame(events)
        ev_df["timestamp"] = pd.to_datetime(ev_df["timestamp"])
        
        # イベント件数を統計表示
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("総イベント数", len(ev_df))
        with col2:
            up_count = len(ev_df[ev_df["event_type"] == "alpha_up"])
            st.metric("上昇トリガー", up_count)
        with col3:
            down_count = len(ev_df[ev_df["event_type"] == "alpha_down"])
            st.metric("下降トリガー", down_count)
        with col4:
            switch_count = len(ev_df[ev_df["event_type"] == "mode_switch"])
            st.metric("モード切替", switch_count)
        
        # イベント種類別の棒グラフ
        st.bar_chart(ev_df["event_type"].value_counts())
        
        # α履歴上にマーカーを重ねる（Streamlitの標準機能で実装）
        if "ema_alpha" in df.columns and "timestamp" in df.columns:
            st.subheader("📈 α推移とトリガーイベント")
            
            # 基本の折れ線グラフ
            chart_data = df.set_index("timestamp")[["ema_alpha"]].copy()
            
            # イベントポイントを追加
            for _, event in ev_df.iterrows():
                event_time = event["timestamp"]
                event_alpha = event["current_alpha"]
                event_type = event["event_type"]
                
                # イベントタイプに応じたマーカー用データ
                marker_col = f"marker_{event_type}"
                if marker_col not in chart_data.columns:
                    chart_data[marker_col] = None
                
                # 最も近いタイムスタンプを見つけてマーカーを配置
                if event_time in chart_data.index:
                    chart_data.loc[event_time, marker_col] = event_alpha
                else:
                    # 最も近い時刻を探す
                    closest_idx = min(chart_data.index, key=lambda x: abs((x - event_time).total_seconds()))
                    chart_data.loc[closest_idx, marker_col] = event_alpha
            
            # グラフ表示（基本線 + マーカー）
            st.line_chart(chart_data[["ema_alpha"]], height=300)
            
            # イベント詳細テーブル
            st.subheader("📋 イベント詳細")
            display_ev_df = ev_df.copy()
            display_ev_df["timestamp"] = display_ev_df["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
            display_ev_df = display_ev_df.sort_values("timestamp", ascending=False)
            
            # イベントタイプの日本語化
            event_type_map = {
                "alpha_up": "📈 α上昇",
                "alpha_down": "📉 α下降",
                "mode_switch": "🔄 モード切替"
            }
            display_ev_df["event_type_jp"] = display_ev_df["event_type"].map(event_type_map)
            
            # 表示用カラムを選択
            display_cols = ["timestamp", "event_type_jp", "prev_alpha", "current_alpha", "alpha_diff", "prev_auto", "current_auto"]
            st.dataframe(display_ev_df[display_cols], use_container_width=True)
            
            # 凡例
            st.caption("📈 α上昇 | 📉 α下降 | 🔄 モード切替")
            
            # ================================
            # ⏱ モード持続時間・切替統計
            # ================================
            st.divider()
            st.subheader("⏱ モード持続時間・切替統計")
            
            # 有効なdurationを抽出
            ev_df_with_duration = ev_df.copy()
            ev_df_with_duration["duration_min"] = pd.to_numeric(ev_df_with_duration.get("duration_min"), errors="coerce")
            valid_df = ev_df_with_duration[ev_df_with_duration["duration_min"].notna() & (ev_df_with_duration["duration_min"] > 0)]
            
            if len(valid_df) > 0:
                # 統計計算
                avg_duration = valid_df["duration_min"].mean()
                max_duration = valid_df["duration_min"].max()
                min_duration = valid_df["duration_min"].min()
                total_duration = valid_df["duration_min"].sum()
                switch_freq = len(valid_df) / (total_duration / 60 + 1e-6)  # 回/時間
                
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("平均持続時間", f"{avg_duration:.2f} 分")
                with col2:
                    st.metric("最長持続時間", f"{max_duration:.2f} 分")
                with col3:
                    st.metric("最短持続時間", f"{min_duration:.2f} 分")
                with col4:
                    st.metric("切替頻度", f"{switch_freq:.2f} 回/時間")
                
                # 時系列グラフ（持続時間の推移）
                st.subheader("📊 持続時間の推移")
                duration_chart = valid_df.set_index("timestamp")[["duration_min"]]
                st.line_chart(duration_chart, height=200)
                
                # モード種別ごとの平均持続時間
                if "event_type" in valid_df.columns:
                    st.subheader("📊 イベント種別別 平均持続時間")
                    avg_by_type = valid_df.groupby("event_type")["duration_min"].mean().round(2)
                    st.bar_chart(avg_by_type)
                    
                    # 詳細統計
                    st.caption("各イベントタイプの平均持続時間")
            else:
                st.info("有効な持続時間データが不足しています。複数のイベントが記録されると統計が表示されます。")
    else:
        st.info("モード切替イベントはまだ記録されていません。プリセットモードを切り替えるとイベントが記録されます。")
    
    st.divider()
    
    # 履歴テーブル
    st.subheader("📋 全履歴")
    display_df = df.copy()
    if "timestamp" in display_df.columns:
        display_df["timestamp"] = display_df["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
    st.dataframe(display_df, use_container_width=True)
    
else:
    st.info("📝 校正データがまだありません。")
    st.markdown("""
    最初のAdaptive実行後に自動生成されます。
    
    **手動で校正プロファイルを保存する場合:**
    ```bash
    curl -X POST "http://127.0.0.1:8200/commander/audit/save_calibration"
    ```
    """)
    
    # 現在のプロファイルがあれば表示
    if current_profile:
        st.divider()
        st.subheader("📄 現在の校正プロファイル")
        st.json(current_profile)

