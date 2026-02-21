# DeepSeek 8b開発環境統合ガイド

## 🎯 概要

DeepSeek 8bを開発パートナーとして統合し、協力体制で開発環境を構築します。

## 📦 構成要素

### 1. DeepSeek開発アシスタント (`deepseek_dev_assistant.py`)
- コードレビュー
- コード改善提案
- バグ修正提案
- ドキュメント生成
- テスト生成
- チャット機能

### 2. Streamlit GUI (`deepseek_dev_integration.py`)
- Webベースの開発統合インターフェース
- 6つのタブで機能を提供
- リアルタイムでDeepSeek 8bと対話

### 3. 既存の統合
- `deepseek_worker_mini.py` - Miniサービスとしての統合
- `deepseek_worker_core.py` - コア実装

## 🚀 使い方

### 1. DeepSeek 8bの起動

DeepSeek 8bがローカルで実行されていることを確認してください。

**Ollamaを使用している場合:**
```bash
ollama serve
ollama run deepseek-chat
```

**その他のAPIサーバーを使用している場合:**
- APIエンドポイントが `http://127.0.0.1:11434/api/generate` で利用可能であることを確認

### 2. 開発アシスタントGUIの起動

```powershell
cd Desktop/gemini_test/compression_project
pwsh -ExecutionPolicy Bypass -File scripts/run_deepseek_dev.ps1
```

または

```bash
streamlit run deepseek_dev_integration.py --server.port 8502
```

ブラウザで `http://127.0.0.1:8502` を開きます。

### 3. 接続設定

1. サイドバーでAPI URLを設定（デフォルト: `http://127.0.0.1:11434/api/generate`）
2. モデル名を設定（デフォルト: `deepseek-chat`）
3. Temperatureや最大トークン数を調整
4. 「🔌 接続」ボタンをクリック

## 🛠️ 機能詳細

### 💬 チャット
- 開発に関する質問に回答
- 会話履歴を保持
- コンテキストを理解した回答

### 🔍 コードレビュー
- コードの品質評価
- バグや潜在的な問題の検出
- 改善提案の生成
- スコアリング（0.0-1.0）

### ✨ 改善提案
- コードの改善案を生成
- パフォーマンス、可読性、セキュリティなどに焦点
- 改善されたコードを提示

### 🐛 バグ修正
- エラーメッセージから問題を特定
- 修正されたコードを生成
- 修正内容の説明を提供

### 📝 ドキュメント生成
- Docstring生成
- README生成
- APIドキュメント生成

### 🧪 テスト生成
- pytest/unittestテストコード生成
- 包括的なテストケースの作成

## 🔗 既存システムとの統合

### Miniサービスとしての統合

既存の`deepseek_worker_mini.py`を使用して、Miniサービスとして統合できます：

```python
from no_stall_ai.no_stall.minis.deepseek_worker_mini import DeepSeekWorkerMini

mini = DeepSeekWorkerMini(
    mini_id="deepseek-dev-assistant",
    base_url="http://127.0.0.1:11434/api/generate",
    model_name="deepseek-chat",
)
```

### NoStallとの統合

NoStallの開発サイクルにDeepSeekを統合：

```python
from no_stall_ai.no_stall.minis.deepseek_dev_assistant import DeepSeekDevAssistant

assistant = DeepSeekDevAssistant()
result = assistant.review_code(code)
```

## 📊 ワークフロー例

### 1. コードレビューワークフロー

```
1. コードを書く
2. DeepSeek開発アシスタントでレビュー
3. 問題点と改善提案を確認
4. コードを改善
5. 再度レビュー
```

### 2. バグ修正ワークフロー

```
1. エラーが発生
2. エラーメッセージをDeepSeekに送信
3. 修正案を確認
4. 修正を適用
5. テストを実行
```

### 3. ドキュメント生成ワークフロー

```
1. コードを書く
2. DeepSeekでドキュメント生成
3. 生成されたドキュメントを確認・編集
4. コードに統合
```

## ⚙️ 設定

### 環境変数

```bash
# DeepSeek API URL（オプション）
export DEEPSEEK_API_URL="http://127.0.0.1:11434/api/generate"

# モデル名（オプション）
export DEEPSEEK_MODEL_NAME="deepseek-chat"
```

### API設定

`deepseek_dev_assistant.py`の`DeepSeekWorkerCore`は以下のAPI形式に対応：

1. **Ollama形式**: `{"response": "..."}`
2. **OpenAI互換形式**: `{"choices": [{"message": {"content": "..."}}]}`
3. **vLLM形式**: `{"choices": [{"text": "..."}]}`

環境に合わせて`deepseek_worker_core.py`のレスポンス解析部分を調整してください。

## 🎨 カスタマイズ

### プロンプトのカスタマイズ

`deepseek_dev_assistant.py`の各`_build_*_prompt`メソッドを編集して、プロンプトをカスタマイズできます。

### 機能の追加

新しい機能を追加する場合：

1. `DeepSeekDevAssistant`クラスに新しいメソッドを追加
2. `deepseek_dev_integration.py`に新しいタブを追加
3. Streamlit UIを実装

## 🔧 トラブルシューティング

### 接続エラー

- DeepSeek 8bが起動しているか確認
- API URLが正しいか確認
- ポートが開いているか確認

### レスポンス形式エラー

- `deepseek_worker_core.py`のレスポンス解析部分を確認
- 実際のAPIレスポンス形式に合わせて調整

### タイムアウトエラー

- `timeout`パラメータを増やす
- DeepSeek 8bの処理能力を確認

## 📚 参考

- [DeepSeek公式](https://www.deepseek.com/)
- [Ollama](https://ollama.ai/)
- [Streamlit](https://streamlit.io/)

## 🤝 協力体制での開発

DeepSeek 8bを開発パートナーとして活用することで：

1. **コードレビュー**: 自動的なコードレビューで品質向上
2. **バグ修正**: 迅速なバグ修正提案
3. **ドキュメント**: 自動ドキュメント生成で保守性向上
4. **テスト**: 包括的なテストコード生成
5. **学習**: 開発に関する質問に回答

これにより、より効率的で高品質な開発環境を構築できます。












