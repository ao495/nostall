"""
deepseek_dev_integration.py
DeepSeek開発統合ツール - Streamlit GUI

DeepSeek 8bを開発環境に統合したGUIツール
"""

import streamlit as st
import sys
from pathlib import Path
from typing import Optional

# パスを追加
sys.path.insert(0, str(Path(__file__).parent))

from no_stall_ai.no_stall.minis.deepseek_dev_assistant import DeepSeekDevAssistant

# ページ設定
st.set_page_config(
    page_title="DeepSeek開発アシスタント",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# カスタムCSS
st.markdown("""
<style>
    .code-block {
        background-color: #f8f9fa;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #007bff;
        font-family: 'Courier New', monospace;
    }
    .suggestion-box {
        background-color: #e7f3ff;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .issue-box {
        background-color: #fff3cd;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
</style>
""", unsafe_allow_html=True)

# セッション状態の初期化
if 'assistant' not in st.session_state:
    st.session_state.assistant = None
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []

# サイドバー - 設定
with st.sidebar:
    st.header("⚙️ DeepSeek設定")
    
    base_url = st.text_input(
        "API URL",
        value="http://127.0.0.1:11434/api/generate",
        help="DeepSeek 8bのAPIエンドポイント"
    )
    
    model_name = st.text_input(
        "モデル名",
        value="deepseek-chat",
        help="使用するモデル名"
    )
    
    temperature = st.slider(
        "Temperature",
        min_value=0.0,
        max_value=2.0,
        value=0.7,
        step=0.1,
        help="創造性のレベル"
    )
    
    max_tokens = st.number_input(
        "最大トークン数",
        min_value=100,
        max_value=4096,
        value=2048,
        step=100
    )
    
    if st.button("🔌 接続", use_container_width=True):
        try:
            st.session_state.assistant = DeepSeekDevAssistant(
                base_url=base_url,
                model_name=model_name,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            st.success("✅ DeepSeekに接続しました")
        except Exception as e:
            st.error(f"❌ 接続に失敗しました: {e}")
    
    st.markdown("---")
    st.header("📊 ステータス")
    if st.session_state.assistant:
        st.success("🟢 接続中")
    else:
        st.warning("🔴 未接続")

# メインUI
st.title("🤖 DeepSeek開発アシスタント")
st.markdown("DeepSeek 8bを開発パートナーとして活用")

# タブ
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "💬 チャット",
    "🔍 コードレビュー",
    "✨ 改善提案",
    "🐛 バグ修正",
    "📝 ドキュメント生成",
    "🧪 テスト生成"
])

# タブ1: チャット
with tab1:
    st.subheader("開発に関する質問")
    
    if not st.session_state.assistant:
        st.warning("⚠️ サイドバーからDeepSeekに接続してください")
    else:
        # チャット履歴表示
        for msg in st.session_state.chat_history:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            
            if role == "user":
                with st.chat_message("user"):
                    st.write(content)
            else:
                with st.chat_message("assistant"):
                    st.write(content)
        
        # 入力
        user_input = st.chat_input("質問を入力...")
        
        if user_input:
            # ユーザーメッセージを追加
            st.session_state.chat_history.append({"role": "user", "content": user_input})
            
            with st.spinner("考え中..."):
                result = st.session_state.assistant.chat(
                    user_input,
                    context=st.session_state.chat_history
                )
            
            if result.get("status") == "ok":
                response = result.get("response", "")
                st.session_state.chat_history.append({"role": "assistant", "content": response})
                st.rerun()
            else:
                st.error(f"エラー: {result.get('error', 'Unknown error')}")

# タブ2: コードレビュー
with tab2:
    st.subheader("コードレビュー")
    
    if not st.session_state.assistant:
        st.warning("⚠️ サイドバーからDeepSeekに接続してください")
    else:
        code_input = st.text_area(
            "レビュー対象のコード",
            height=300,
            placeholder="コードを貼り付けてください..."
        )
        
        file_path = st.text_input("ファイルパス（オプション）")
        context = st.text_area("追加コンテキスト（オプション）")
        
        if st.button("🔍 レビュー実行", use_container_width=True):
            if code_input:
                with st.spinner("レビュー中..."):
                    result = st.session_state.assistant.review_code(
                        code_input,
                        file_path=file_path if file_path else None,
                        context=context if context else None,
                    )
                
                if result.get("status") == "ok":
                    st.success("✅ レビュー完了")
                    
                    # スコア表示
                    score = result.get("score", 0.0)
                    st.metric("コード品質スコア", f"{score:.2f}")
                    
                    # サマリー
                    summary = result.get("summary", "")
                    if summary:
                        st.markdown("### 📋 サマリー")
                        st.info(summary)
                    
                    # 問題点
                    issues = result.get("issues", [])
                    if issues:
                        st.markdown("### ⚠️ 問題点")
                        for issue in issues:
                            st.markdown(f"""
                            <div class="issue-box">
                                <strong>{issue.get('type', 'unknown')}</strong> (Line {issue.get('line', '?')}): 
                                {issue.get('message', '')}
                            </div>
                            """, unsafe_allow_html=True)
                    
                    # 改善提案
                    suggestions = result.get("suggestions", [])
                    if suggestions:
                        st.markdown("### 💡 改善提案")
                        for suggestion in suggestions:
                            st.markdown(f"""
                            <div class="suggestion-box">
                                <strong>{suggestion.get('type', 'suggestion')}</strong>: 
                                {suggestion.get('message', '')}
                            </div>
                            """, unsafe_allow_html=True)
                else:
                    st.error(f"エラー: {result.get('error', 'Unknown error')}")
            else:
                st.warning("コードを入力してください")

# タブ3: 改善提案
with tab3:
    st.subheader("コード改善提案")
    
    if not st.session_state.assistant:
        st.warning("⚠️ サイドバーからDeepSeekに接続してください")
    else:
        code_input = st.text_area(
            "改善対象のコード",
            height=300,
            placeholder="コードを貼り付けてください..."
        )
        
        focus = st.selectbox(
            "焦点",
            ["なし", "performance", "readability", "security", "maintainability"]
        )
        
        if st.button("✨ 改善提案生成", use_container_width=True):
            if code_input:
                with st.spinner("改善案を生成中..."):
                    result = st.session_state.assistant.suggest_improvements(
                        code_input,
                        focus=focus if focus != "なし" else None,
                    )
                
                if result.get("status") == "ok":
                    st.success("✅ 改善提案生成完了")
                    
                    # 改善提案
                    suggestions = result.get("suggestions", [])
                    if suggestions:
                        st.markdown("### 💡 改善提案")
                        for suggestion in suggestions:
                            st.info(suggestion)
                    
                    # 改善されたコード
                    improved_code = result.get("improved_code", "")
                    if improved_code:
                        st.markdown("### 📝 改善されたコード")
                        st.code(improved_code, language="python")
                else:
                    st.error(f"エラー: {result.get('error', 'Unknown error')}")
            else:
                st.warning("コードを入力してください")

# タブ4: バグ修正
with tab4:
    st.subheader("バグ修正提案")
    
    if not st.session_state.assistant:
        st.warning("⚠️ サイドバーからDeepSeekに接続してください")
    else:
        code_input = st.text_area(
            "バグがあるコード",
            height=200,
            placeholder="コードを貼り付けてください..."
        )
        
        error_message = st.text_input("エラーメッセージ（オプション）")
        test_case = st.text_area("テストケース（オプション）", height=100)
        
        if st.button("🐛 バグ修正", use_container_width=True):
            if code_input:
                with st.spinner("修正案を生成中..."):
                    result = st.session_state.assistant.fix_bug(
                        code_input,
                        error_message=error_message if error_message else None,
                        test_case=test_case if test_case else None,
                    )
                
                if result.get("status") == "ok":
                    st.success("✅ 修正案生成完了")
                    
                    # 説明
                    explanation = result.get("explanation", "")
                    if explanation:
                        st.markdown("### 📋 修正内容の説明")
                        st.info(explanation)
                    
                    # 修正されたコード
                    fixed_code = result.get("fixed_code", "")
                    if fixed_code:
                        st.markdown("### 📝 修正されたコード")
                        st.code(fixed_code, language="python")
                else:
                    st.error(f"エラー: {result.get('error', 'Unknown error')}")
            else:
                st.warning("コードを入力してください")

# タブ5: ドキュメント生成
with tab5:
    st.subheader("ドキュメント生成")
    
    if not st.session_state.assistant:
        st.warning("⚠️ サイドバーからDeepSeekに接続してください")
    else:
        code_input = st.text_area(
            "ドキュメント化対象のコード",
            height=300,
            placeholder="コードを貼り付けてください..."
        )
        
        doc_type = st.selectbox(
            "ドキュメントタイプ",
            ["docstring", "readme", "api_doc"]
        )
        
        if st.button("📝 ドキュメント生成", use_container_width=True):
            if code_input:
                with st.spinner("ドキュメントを生成中..."):
                    result = st.session_state.assistant.generate_documentation(
                        code_input,
                        doc_type=doc_type,
                    )
                
                if result.get("status") == "ok":
                    st.success("✅ ドキュメント生成完了")
                    
                    documentation = result.get("documentation", "")
                    if documentation:
                        st.markdown("### 📄 生成されたドキュメント")
                        st.markdown(documentation)
                else:
                    st.error(f"エラー: {result.get('error', 'Unknown error')}")
            else:
                st.warning("コードを入力してください")

# タブ6: テスト生成
with tab6:
    st.subheader("テストコード生成")
    
    if not st.session_state.assistant:
        st.warning("⚠️ サイドバーからDeepSeekに接続してください")
    else:
        code_input = st.text_area(
            "テスト対象のコード",
            height=300,
            placeholder="コードを貼り付けてください..."
        )
        
        test_framework = st.selectbox(
            "テストフレームワーク",
            ["pytest", "unittest"]
        )
        
        if st.button("🧪 テスト生成", use_container_width=True):
            if code_input:
                with st.spinner("テストコードを生成中..."):
                    result = st.session_state.assistant.generate_tests(
                        code_input,
                        test_framework=test_framework,
                    )
                
                if result.get("status") == "ok":
                    st.success("✅ テストコード生成完了")
                    
                    test_code = result.get("test_code", "")
                    if test_code:
                        st.markdown("### 🧪 生成されたテストコード")
                        st.code(test_code, language="python")
                else:
                    st.error(f"エラー: {result.get('error', 'Unknown error')}")
            else:
                st.warning("コードを入力してください")

# フッター
st.markdown("---")
st.markdown(
    "<div style='text-align: center; color: #6c757d;'>"
    "DeepSeek 8b開発アシスタント | 開発パートナーとして活用"
    "</div>",
    unsafe_allow_html=True
)












