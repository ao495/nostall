# 🚀 NoStall Mini Orchestrator (Ultimate LaunchPad)

NoStall Miniネットワークを一括起動・管理するオーケストレーターです。

## 📁 構成

```
orchestrator/
├── launchpad.py          # メインオーケストレーター
├── minis_config.json     # Mini設定ファイル
├── process_utils.py      # プロセス管理ユーティリティ
├── health_checker.py     # ヘルスチェックユーティリティ
└── __init__.py           # パッケージ初期化
```

## 🚀 使い方

### 全Miniを一括起動

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project
python orchestrator/launchpad.py
```

### 全Miniを停止

```powershell
python orchestrator/launchpad.py --stop
```

### カスタム設定ファイルを使用

```powershell
python orchestrator/launchpad.py --config orchestrator/custom_config.json
```

## ⚙️ 設定ファイル (minis_config.json)

各Miniの設定をJSON形式で定義します：

```json
{
  "hub": {
    "type": "core",
    "script": "scripts/run_hub.ps1",
    "port": 8100,
    "depends_on": []
  },
  "commander": {
    "type": "core",
    "script": "scripts/run_commander.ps1",
    "port": 8200,
    "depends_on": ["hub"]
  },
  ...
}
```

### 設定項目

- **type**: Miniのタイプ（core, router, clarify, commitなど）
- **script**: 起動スクリプトのパス（プロジェクトルート基準）
- **port**: 使用ポート番号
- **depends_on**: 依存するMiniの名前リスト（先に起動される）
- **depth**: Clarify Miniの深度（オプション）

## 🔧 機能

### 自動依存解決

`depends_on`で指定されたMiniが先に起動され、ヘルスチェックが完了してから次のMiniが起動されます。

### ポート管理

- ポートが使用中の場合、自動的にプロセスを終了
- 起動後のヘルスチェックで動作確認

### ヘルスチェック

各Mini起動後、HTTPエンドポイント（`/`）にアクセスして正常動作を確認します。

## 📝 新しいMiniを追加する方法

1. `minis_config.json`に新しいエントリを追加：

```json
{
  "new_mini": {
    "type": "clarify",
    "script": "scripts/run_new_mini.ps1",
    "port": 8300,
    "depth": 1,
    "depends_on": ["hub", "router"]
  }
}
```

2. 起動スクリプト（`scripts/run_new_mini.ps1`）を作成
3. `python orchestrator/launchpad.py`で起動

## 🛠️ 依存パッケージ

- `psutil`: プロセス管理
- `requests`: HTTPヘルスチェック

インストール：

```powershell
pip install psutil requests
```

## 🎯 動作フロー

1. 設定ファイルを読み込み
2. 依存関係を解析
3. 依存順にMiniを起動：
   - 依存Miniのヘルスチェック待機
   - ポートの空き確認・解放
   - PowerShellスクリプトで起動
   - ヘルスチェックで動作確認
4. 全Mini起動完了

## 🐛 トラブルシューティング

### ポートが解放されない

```powershell
# 手動でポートを解放
python orchestrator/launchpad.py --stop
```

### Miniが起動しない

- スクリプトパスが正しいか確認
- ポート番号が競合していないか確認
- ログファイルを確認（`no_stall_ai/no_stall/logs/`）

### ヘルスチェックがタイムアウト

- Miniの起動スクリプトでHTTPエンドポイント（`/`または`/health`）が有効か確認
- `health_checker.py`の`timeout`値を調整

## 📚 関連ファイル

- `scripts/run_hub.ps1`: Hub起動スクリプト
- `scripts/run_commander.ps1`: Commander起動スクリプト
- `scripts/run_mini_clarify_001.ps1`: Clarify Mini起動スクリプト
- `scripts/run_mini_commit_001.ps1`: Commit Mini起動スクリプト













