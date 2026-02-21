# LLM自動検出・最適化レコメンドシステムガイド

## 🎯 概要

システム内で使用可能なLLMを自動検出し、最適化レコメンドを提供するシステム。

## 📦 構成要素

### 1. LLM Detector Mini (`llm_detector_mini.py`)
- ローカルLLM（Ollama、vLLM、LM Studio等）の自動検出
- APIエンドポイントの自動検出
- LLM性能の評価
- ポートスキャン機能

### 2. LLM Optimizer Mini (`llm_optimizer_mini.py`)
- 検出されたLLMに基づく最適化レコメンド生成
- 使用シナリオ別の推奨
- 設定最適化提案
- 統合方法の提案

### 3. Commander統合 (`commander_enhanced.py`)
- `detect_and_optimize_llms()` - 統合メソッド

### 4. GUI統合 (`nostall_mini_gui.py`)
- 「🤖 LLM検出・最適化」ボタン
- 検出結果表示
- 最適化レコメンド表示

## 🚀 使い方

### 1. Miniサービスを起動

```powershell
# LLM Detector Mini (Port 8402)
pwsh -ExecutionPolicy Bypass -File scripts/run_llm_detector.ps1

# LLM Optimizer Mini (Port 8403)
pwsh -ExecutionPolicy Bypass -File scripts/run_llm_optimizer.ps1
```

### 2. Commanderから使用

```python
from no_stall_ai.no_stall.commander_enhanced import EnhancedCommander

commander = EnhancedCommander()

# LLM検出と最適化レコメンド
result = commander.detect_and_optimize_llms(
    use_case="code",  # general, code, analysis, chat
    priority="performance",  # performance, quality, cost
)

# 検出結果
detection = result["detection"]
detected_llms = detection["detected_llms"]

# 最適化レコメンド
optimization = result["optimization"]
recommended_llm = optimization["recommended_llm"]
settings = optimization["optimization_settings"]
```

### 3. GUIから使用

```powershell
streamlit run nostall_mini_gui.py
```

サイドバーの「🤖 LLM検出・最適化」ボタンをクリック

## 🔍 検出されるLLM

### サポートプロバイダー
- **Ollama** (`http://127.0.0.1:11434`)
- **vLLM** (`http://127.0.0.1:8000`)
- **LM Studio** (`http://127.0.0.1:1234`)
- **OpenAI互換API** (カスタムポート)

### 検出情報
- エンドポイントURL
- プロバイダータイプ
- 利用可能なモデルリスト
- レイテンシ
- ステータス（available/unavailable）

## 💡 最適化レコメンド

### 使用シナリオ別設定

#### general（汎用）
- Temperature: 0.7
- Max Tokens: 2048
- 推奨モデル: deepseek-chat, llama, mistral

#### code（コード生成）
- Temperature: 0.2
- Max Tokens: 4096
- 推奨モデル: deepseek-coder, codellama, starcoder

#### analysis（分析）
- Temperature: 0.1
- Max Tokens: 4096
- 推奨モデル: deepseek-chat, llama, mistral

#### chat（チャット）
- Temperature: 0.8
- Max Tokens: 1024
- 推奨モデル: deepseek-chat, llama, mistral

### 優先度別設定

#### performance（パフォーマンス重視）
- Temperatureを10%低減
- Max Tokensを制限（1536まで）

#### quality（品質重視）
- Temperatureを10%増加
- Max Tokensを拡張（4096まで）

## 📊 APIエンドポイント

### LLM Detector Mini (Port 8402)

```bash
# LLM検出
POST /api/detect
{
  "scan_local": true,
  "scan_ports": [11434, 8000, 1234],
  "timeout": 2
}

# パフォーマンステスト
POST /api/test?endpoint=http://127.0.0.1:11434&model=deepseek-chat

# ステータス取得
GET /api/status
```

### LLM Optimizer Mini (Port 8403)

```bash
# 最適化レコメンド生成
POST /api/optimize
{
  "detected_llms": [...],
  "use_case": "code",
  "priority": "performance"
}

# ステータス取得
GET /api/status
```

## 🔄 ワークフロー

1. **LLM Detector Mini**がシステムをスキャン
2. 利用可能なLLMを検出
3. **LLM Optimizer Mini**が最適化レコメンドを生成
4. 使用シナリオと優先度に基づいて推奨
5. 統合コード例と設定を提供

## ⚙️ カスタマイズ

### エンドポイントの追加

`llm_detector_mini.py`の`common_endpoints`に追加：

```python
self.common_endpoints = [
    "http://127.0.0.1:11434",  # Ollama
    "http://127.0.0.1:8000",   # vLLM
    "http://your-custom-endpoint:port",  # カスタム
]
```

### 使用シナリオの追加

`llm_optimizer_mini.py`の`use_case_configs`に追加：

```python
self.use_case_configs = {
    "your_use_case": {
        "temperature": 0.5,
        "max_tokens": 2048,
        "priority_models": ["model1", "model2"],
    },
}
```

## 📈 使用例

### DeepSeek 8bの自動検出と統合

```python
commander = EnhancedCommander()
result = commander.detect_and_optimize_llms(use_case="code")

recommended = result["optimization"]["recommended_llm"]
settings = result["optimization"]["optimization_settings"]

# 推奨設定でDeepSeek Worker Coreを初期化
from no_stall_ai.no_stall.minis.deepseek_worker_core import DeepSeekWorkerCore

worker = DeepSeekWorkerCore(
    base_url=settings["base_url"],
    model_name=settings["model"],
    temperature=settings["temperature"],
    max_tokens=settings["max_tokens"],
)
```

## 🎯 まとめ

- ✅ LLM自動検出: システム内のLLMを自動検出
- ✅ 最適化レコメンド: 使用シナリオに基づく推奨
- ✅ 統合ガイド: コード例と設定を提供
- ✅ Commander統合: ワンコマンドで検出+最適化
- ✅ GUI統合: ワンクリックでLLM検出

これにより、DeepSeek 8bなどのLLMを自動検出し、最適な設定で統合できます。












