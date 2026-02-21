# Phase 1.5: 実パッケージ検証ガイド

## 概要

Phase 1.5では、NoStallのFactory Layerが実際の外部サービス（TestPyPI、GitHub、Stripe）と連携して動作することを確認します。

## 事前準備

### 1. TestPyPI/PyPI認証設定

#### `.pypirc`ファイルの作成

ホームディレクトリ（`~/.pypirc`）に以下の内容でファイルを作成：

```ini
[distutils]
index-servers =
    testpypi
    pypi

[testpypi]
repository = https://test.pypi.org/legacy/
username = __token__
password = pypi-xxxxxxxxxxxxx

[pypi]
repository = https://upload.pypi.org/legacy/
username = __token__
password = pypi-xxxxxxxxxxxxx
```

**取得方法:**
1. [TestPyPI](https://test.pypi.org/) または [PyPI](https://pypi.org/) にアカウント作成
2. Account settings → API tokens からトークンを生成
3. トークンを `.pypirc` の `password` に設定

### 2. GitHub認証設定

#### 環境変数の設定

```bash
# Windows (PowerShell)
$env:GITHUB_TOKEN="ghp_xxxxxxxxxxxxx"

# Linux/Mac
export GITHUB_TOKEN="ghp_xxxxxxxxxxxxx"
```

**取得方法:**
1. GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic)
2. "Generate new token" をクリック
3. スコープ: `repo` を選択
4. トークンを生成して環境変数に設定

### 3. Stripe認証設定

#### 環境変数の設定

```bash
# Windows (PowerShell)
$env:STRIPE_SECRET_KEY="sk_test_xxxxxxxxxxxxx"

# Linux/Mac
export STRIPE_SECRET_KEY="sk_test_xxxxxxxxxxxxx"
```

**取得方法:**
1. [Stripe Dashboard](https://dashboard.stripe.com/) にログイン
2. Developers → API keys
3. Secret key をコピーして環境変数に設定

### 4. Slack通知設定（オプション）

```bash
# Windows (PowerShell)
$env:SLACK_WEBHOOK_URL="https://hooks.slack.com/services/YOUR/WEBHOOK/URL"

# Linux/Mac
export SLACK_WEBHOOK_URL="https://hooks.slack.com/services/YOUR/WEBHOOK/URL"
```

**取得方法:**
1. Slack → Apps → Incoming Webhooks
2. Webhook URL を生成
3. 環境変数に設定

## テストパッケージの作成

### 方法1: 自動生成スクリプトを使用

```bash
python scripts/create_test_package.py
```

### 方法2: 手動作成

1. `test_packages/` ディレクトリを作成
2. 最小限のPythonパッケージ構造を作成：

```
test_packages/
└── test_mini/
    ├── __init__.py
    ├── main.py
    ├── README.md
    ├── pyproject.toml
    └── setup.cfg
```

**`pyproject.toml` の例:**

```toml
[project]
name = "test-mini"
version = "0.1.0"
description = "Test package for NoStall Factory Layer"
authors = [{name = "NoStall", email = "test@nostall.ai"}]
requires-python = ">=3.8"
dependencies = []
```

## 検証手順

### ステップ1: テストパッケージの準備

```bash
# テストパッケージを作成
python scripts/create_test_package.py

# パッケージの場所を確認
ls test_packages/test_mini/
```

### ステップ2: パッケージ登録（TestPyPI）

```bash
curl -X POST http://localhost:8000/api/factory/register \
  -H "Content-Type: application/json" \
  -d '{
    "package_name": "test-mini",
    "package_path": "test_packages/test_mini",
    "version": "0.1.0",
    "description": "Test package for NoStall Factory Layer",
    "author": "NoStall",
    "author_email": "test@nostall.ai",
    "repository_url": "https://github.com/your-org/test-mini",
    "target": "testpypi"
  }'
```

### ステップ3: GitHubリリース作成

```bash
curl -X POST http://localhost:8000/api/factory/release \
  -H "Content-Type: application/json" \
  -d '{
    "repository": "your-org/test-mini",
    "version": "0.1.0",
    "changelog": "auto"
  }'
```

### ステップ4: 一括実行（登録＋リリース）

```bash
curl -X POST http://localhost:8000/api/factory/register_and_release \
  -H "Content-Type: application/json" \
  -d '{
    "package_name": "test-mini",
    "package_path": "test_packages/test_mini",
    "version": "0.1.0",
    "description": "Test package for NoStall Factory Layer",
    "author": "NoStall",
    "author_email": "test@nostall.ai",
    "repository": "your-org/test-mini"
  }'
```

### ステップ5: Stripe販売登録

```bash
curl -X POST http://localhost:8000/api/factory/sell \
  -H "Content-Type: application/json" \
  -d '{
    "package_name": "test-mini",
    "version": "0.1.0",
    "description": "Test package for NoStall Factory Layer",
    "pricing_tiers": [
      {"plan": "free", "amount": 0},
      {"plan": "pro", "amount": 1000},
      {"plan": "business", "amount": 5000}
    ]
  }'
```

### ステップ6: 売上追跡

```bash
curl -X GET "http://localhost:8000/api/factory/sales?period_days=30"
```

### ステップ7: 自動再投資

```bash
curl -X POST http://localhost:8000/api/factory/reinvest \
  -H "Content-Type: application/json" \
  -d '{
    "reinvest_ratio": 0.5,
    "reserve_ratio": 0.3,
    "experiment_ratio": 0.2
  }'
```

## 確認ポイント

### ✅ 成功の確認

1. **TestPyPI登録**
   - TestPyPIのパッケージページで確認
   - `pip install -i https://test.pypi.org/simple/ test-mini` でインストール可能か確認

2. **GitHubリリース**
   - GitHubリポジトリのReleasesページで確認
   - タグが作成されているか確認

3. **Stripe販売**
   - Stripe Dashboard → Products で確認
   - Checkoutリンクが生成されているか確認

4. **Slack通知**
   - 以下の通知が届くことを確認：
     - 📦 Factory Layer: REGISTER (Status: OK)
     - 🚀 Factory Layer: RELEASE (Status: OK)
     - 💰 Factory Layer: SELL (Status: OK)

5. **ダッシュボード**
   - Streamlitダッシュボードで操作履歴が表示されることを確認
   - 統計情報が更新されることを確認

## トラブルシューティング

### TestPyPIアップロード失敗

**エラー:** `HTTPError: 400 Client Error: Invalid or non-existent authentication information`

**解決方法:**
- `.pypirc` ファイルのパスを確認（`~/.pypirc`）
- トークンが正しいか確認
- パッケージ名が既に存在しないか確認

### GitHubリリース作成失敗

**エラー:** `401 Unauthorized`

**解決方法:**
- `GITHUB_TOKEN` 環境変数が設定されているか確認
- トークンに `repo` スコープがあるか確認
- リポジトリへの書き込み権限があるか確認

### Stripe API エラー

**エラー:** `Invalid API Key`

**解決方法:**
- `STRIPE_SECRET_KEY` 環境変数が設定されているか確認
- Test mode のキーを使用しているか確認（`sk_test_` で始まる）
- APIキーが有効か確認

## 次のステップ

Phase 1.5の検証が成功したら：

1. **本番環境への移行**
   - PyPI（TestPyPIではなく）への登録
   - 本番Stripeアカウントの使用
   - 本番GitHubリポジトリの使用

2. **自動化の強化**
   - CI/CDパイプラインとの統合
   - 複数パッケージの一括処理
   - カスタムワークフローの定義

3. **監視とアラート**
   - エラー通知の強化
   - パフォーマンス監視
   - コスト分析

## 参考リンク

- [TestPyPI Documentation](https://test.pypi.org/help/)
- [GitHub REST API Documentation](https://docs.github.com/en/rest)
- [Stripe API Documentation](https://stripe.com/docs/api)
- [Factory Layer Documentation](./factory_layer.md)



