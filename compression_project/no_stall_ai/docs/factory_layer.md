# Factory Layer ドキュメント

## 概要

Factory Layerは、NoStallが生成した作品（Mini/CLI）を自動的に品質保証、登録、公開、販売、収益分析、再投資まで行う「自走型収益エコシステム」の中核システムです。

## アーキテクチャ

```
NoStall Core (🧠)
  ├─ Clarify（生成AI）
  ├─ Pattern Learning（学習・最適化）
  └─ Commander（統括）
      ↓
Factory Layer (⚙️)
  ├─ Phase 1: 登録・リリース自動化
  │   ├─ TestPyPIMini（パッケージ登録）
  │   └─ GitHubReleaseMini（リリース公開）
  ├─ Phase 2: 品質保証ライン
  │   ├─ TestRunnerMini（テスト実行）
  │   ├─ PackageCheckerMini（品質検証）
  │   └─ AutoVersionMini（バージョン管理）
  └─ Phase 3: 収益化ライン
      ├─ StripeMini（販売・決済）
      ├─ SalesTrackerMini（売上分析）
      └─ AutoReinvestMini（自動再投資）
      ↓
Revenue Loop (💰)
  └─ 自己循環型AI経済体
```

## コンポーネント

### Factory Hub

Factory Layerの統括システム。各Factory Miniを管理し、Commander APIから呼び出し可能にします。

**主要メソッド:**
- `register_package()` - パッケージ登録
- `create_release()` - GitHubリリース作成
- `register_and_release()` - 一括実行
- `run_tests()` - テスト実行
- `run_check()` - パッケージチェック
- `auto_version()` - バージョン自動更新
- `sell_product()` - 販売登録
- `track_sales()` - 売上追跡
- `reinvest()` - 自動再投資
- `get_status()` - 状態確認
- `get_dashboard_data()` - ダッシュボードデータ取得

### Phase 1: 登録・リリース自動化

#### TestPyPIMini

PythonパッケージをTestPyPI/PyPIに自動登録します。

**機能:**
- `build_dist()` - パッケージビルド（sdist + wheel）
- `upload_testpypi()` - TestPyPIへのアップロード
- `verify_upload()` - アップロード確認
- `register_package()` - 一括実行

**認証:**
- `.pypirc`ファイルまたは環境変数で設定

#### GitHubReleaseMini

GitHubリリースを自動生成・公開します。

**機能:**
- `create_tag()` - Gitタグ作成
- `generate_changelog()` - 変更履歴生成
- `publish_release()` - GitHub API経由でリリース公開
- `create_release()` - 一括実行

**認証:**
- `GITHUB_TOKEN`環境変数で設定

### Phase 2: 品質保証ライン

#### TestRunnerMini

pytestを自動実行し、結果をJSON形式で出力します。

**機能:**
- `run_tests()` - pytest実行
- `_parse_pytest_output()` - 結果解析
- `_export_log()` - ログ出力

#### PackageCheckerMini

パッケージの品質を自動診断します。

**機能:**
- `check_readme()` - README存在・内容量確認
- `check_dependencies()` - 依存関係検証
- `check_metadata()` - メタデータ整合性チェック
- `check_license()` - ライセンスファイル確認
- `check_package()` - 一括実行

#### AutoVersionMini

Git履歴を解析し、Semantic Versioningに基づいてバージョンを自動更新します。

**機能:**
- `detect_change_type()` - 変更タイプ検出（feat/fix/docs等）
- `increment_version()` - バージョン更新（SemVer）
- `update_files()` - pyproject.toml/setup.cfg更新
- `auto_version()` - 一括実行

### Phase 3: 収益化ライン

#### StripeMini

Stripe経由で商品・価格プランを自動登録し、決済リンクを生成します。

**機能:**
- `create_product()` - 商品作成
- `create_price_tier()` - 価格プラン作成（Free/Pro/Business）
- `generate_checkout_link()` - チェックアウトリンク生成
- `sync_with_factory()` - Factory Hub連携

**認証:**
- `STRIPE_SECRET_KEY`環境変数で設定

#### SalesTrackerMini

Stripeから売上データを自動取得・分析します。

**機能:**
- `fetch_sales()` - 期間指定で売上取得
- `summarize_performance()` - パフォーマンス集計
- `export_dashboard()` - レポート出力
- `track_sales()` - 一括実行

#### AutoReinvestMini

売上データを分析し、開発・API費用・貯蓄などに自動再配分します。

**機能:**
- `analyze_profit()` - 利益分析
- `allocate_budget()` - 予算配分
- `generate_report()` - 再投資レポート生成
- `reinvest()` - 一括実行

**配分比率（デフォルト）:**
- 開発再投資: 50%
- 貯蓄: 30%
- 実験予算: 20%

## Commander API エンドポイント

### 登録・リリース

#### `POST /api/factory/register`

パッケージをTestPyPI/PyPIに登録します。

**リクエスト例:**
```json
{
  "package_name": "my_package",
  "package_path": "packages/my_package",
  "version": "1.0.0",
  "description": "My package description",
  "author": "Author Name",
  "author_email": "author@example.com",
  "repository_url": "https://github.com/user/repo",
  "target": "testpypi"
}
```

#### `POST /api/factory/release`

GitHubリリースを作成します。

**リクエスト例:**
```json
{
  "repository": "user/repo",
  "version": "1.0.0",
  "changelog": "Release notes"
}
```

#### `POST /api/factory/register_and_release`

登録とリリースを一括実行します。

#### `GET /api/factory/status`

パッケージ・リリースの状態を確認します。

### 品質保証

#### `POST /api/factory/test`

テストを実行します。

**リクエスト例:**
```json
{
  "package_path": "packages/my_package",
  "test_pattern": "test_*.py",
  "verbose": false,
  "coverage": false
}
```

#### `POST /api/factory/check`

パッケージチェックを実行します。

**リクエスト例:**
```json
{
  "package_path": "packages/my_package"
}
```

#### `POST /api/factory/autoversion`

バージョンを自動更新します。

**リクエスト例:**
```json
{
  "package_path": "packages/my_package"
}
```

### 収益化

#### `POST /api/factory/sell`

商品を販売登録します。

**リクエスト例:**
```json
{
  "product_name": "My Product",
  "description": "Product description",
  "price_tiers": [
    {"plan": "free", "amount": 0},
    {"plan": "pro", "amount": 1000},
    {"plan": "business", "amount": 5000}
  ]
}
```

#### `GET /api/factory/sales`

売上追跡を実行します。

**クエリパラメータ:**
- `period_days` (int, デフォルト: 30) - 取得期間（日数）
- `export` (bool, デフォルト: True) - レポート出力

#### `POST /api/factory/reinvest`

自動再投資を実行します。

**リクエスト例:**
```json
{
  "api_cost_ratio": 0.2,
  "infra_cost_ratio": 0.1,
  "reinvest_ratio": 0.5,
  "reserve_ratio": 0.3,
  "experiment_ratio": 0.2
}
```

### ダッシュボード

#### `GET /api/factory/dashboard`

Factory Layerのダッシュボードデータを取得します。

**レスポンス例:**
```json
{
  "status": "ok",
  "timestamp": "2024-01-01T00:00:00Z",
  "statistics": {
    "total_operations": 100,
    "successful_operations": 95,
    "failed_operations": 5,
    "success_rate": 95.0,
    "operations_by_type": {
      "register": 30,
      "release": 30,
      "test": 20,
      "check": 10,
      "sell": 5,
      "sales": 3,
      "reinvest": 2
    },
    "average_execution_time_ms": 1234.56
  },
  "minis_status": {
    "testpypi": true,
    "github_release": true,
    "test_runner": true,
    "package_checker": true,
    "auto_version": true,
    "stripe": true,
    "sales_tracker": true,
    "auto_reinvest": true
  },
  "recent_history": [...],
  "reports": {
    "latest_sales_report": "logs/sales/sales_report_20240101_000000.json",
    "latest_reinvest_report": "logs/reinvest/reinvest_report_20240101_000000.json"
  }
}
```

## パターン学習統合

Factory Layerの実行結果は自動的に`PatternRegistry`に記録され、NoStallの学習データとして活用されます。

**記録される情報:**
- 操作タイプ（register, release, test, etc.）
- 実行結果（success/failure）
- 実行時間
- メタデータ（パッケージ名、バージョン、売上額など）

## 通知機能

Factory Layerの各種イベント（登録、リリース、販売、再投資など）を自動的にSlack/Discordに通知します。

### 設定方法

#### Slack通知

環境変数を設定:

```bash
export SLACK_WEBHOOK_URL=https://hooks.slack.com/services/YOUR/WEBHOOK/URL
```

#### Discord通知

環境変数を設定:

```bash
export DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/YOUR/WEBHOOK/URL
```

#### 通知レベル制御

環境変数で通知レベルを制御できます:

```bash
export FACTORY_NOTIFICATION_LEVEL=all  # all, success, error, none
```

- `all`: すべてのイベントを通知
- `success`: 成功時のみ通知
- `error`: エラー時のみ通知
- `none`: 通知を無効化

### 通知されるイベント

- **📦 パッケージ登録** (`register`): TestPyPI/PyPIへの登録完了
- **🚀 GitHubリリース** (`release`): GitHubリリース作成完了
- **🧪 テスト実行** (`test`): テスト実行完了
- **✅ パッケージチェック** (`check`): 品質チェック完了
- **🔢 バージョン更新** (`autoversion`): バージョン自動更新完了
- **💰 販売登録** (`sell`): Stripe商品登録完了
- **📊 売上追跡** (`sales`): 売上データ取得完了
- **🔄 自動再投資** (`reinvest`): 再投資実行完了

### 通知例

#### Slack通知例

```
📦 Factory Layer: REGISTER
Status: OK
Message: Package registered: my_package v1.0.0 to testpypi
package_name: my_package
version: 1.0.0
target: testpypi
execution_time_ms: 1234.56
Timestamp: 2024-01-01T00:00:00Z
```

#### Discord通知例

```
📦 Factory Layer: REGISTER
Package registered: my_package v1.0.0 to testpypi
[Fields: package_name, version, target, execution_time_ms]
```

## 認証設定

### TestPyPI/PyPI

`.pypirc`ファイルを作成:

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

### GitHub

環境変数を設定:

```bash
export GITHUB_TOKEN=ghp_xxxxxxxxxxxxx
```

### Stripe

環境変数を設定:

```bash
export STRIPE_SECRET_KEY=sk_test_xxxxxxxxxxxxx
```

## ログ出力

Factory Layerの実行ログは以下のディレクトリに出力されます:

- `logs/factory/` - テスト結果、パッケージチェック結果
- `logs/sales/` - 売上レポート
- `logs/reinvest/` - 再投資レポート

## 使用例

### 完全自動出荷ライン

```python
# 1. テスト実行
POST /api/factory/test
{
  "package_path": "packages/my_package"
}

# 2. パッケージチェック
POST /api/factory/check
{
  "package_path": "packages/my_package"
}

# 3. バージョン自動更新
POST /api/factory/autoversion
{
  "package_path": "packages/my_package"
}

# 4. 登録・リリース一括実行
POST /api/factory/register_and_release
{
  "package_name": "my_package",
  "package_path": "packages/my_package",
  "repository": "user/repo"
}

# 5. 販売登録
POST /api/factory/sell
{
  "product_name": "My Product",
  "price_tiers": [...]
}
```

### 収益ループ

```python
# 1. 売上追跡
GET /api/factory/sales?period_days=30

# 2. 自動再投資
POST /api/factory/reinvest
{
  "reinvest_ratio": 0.5,
  "reserve_ratio": 0.3,
  "experiment_ratio": 0.2
}
```

## トラブルシューティング

### TestPyPIアップロード失敗

- `.pypirc`ファイルの認証情報を確認
- パッケージ名が既に存在しないか確認
- バージョン番号が正しいか確認

### GitHubリリース作成失敗

- `GITHUB_TOKEN`環境変数が設定されているか確認
- リポジトリへの書き込み権限があるか確認
- タグが既に存在しないか確認

### Stripe API エラー

- `STRIPE_SECRET_KEY`環境変数が設定されているか確認
- APIキーが有効か確認
- レート制限に達していないか確認

## 今後の拡張

- [ ] 複数パッケージの一括処理
- [ ] カスタムワークフロー定義
- [ ] 通知機能（Slack、メール等）
- [ ] レポート自動生成（PDF、HTML）
- [ ] ダッシュボードUI（Webインターフェース）

