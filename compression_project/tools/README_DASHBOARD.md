# NoStall Commander CLI ダッシュボード

## 概要

`nostall_dashboard_cli.py` は、NoStall Commander の状態を「1コマンド」で俯瞰できる開発者向け CLI ツールです。

## 使用方法

### 基本的な使い方

```bash
# デフォルト設定で起動（http://127.0.0.1:8200/commander）
python tools/nostall_dashboard_cli.py

# カスタムベースURLで起動
python tools/nostall_dashboard_cli.py --base-url http://localhost:8200/commander
```

### メニュー

起動すると、以下のメニューが表示されます：

```
======================================================================
  NoStall Commander CLI ダッシュボード
======================================================================

ベースURL: http://127.0.0.1:8200/commander

メニュー:
  1: Health / Connectivity の取得
  2: 単発 Relay テスト（テキスト入力 → 結果表示）
  3: 簡易 Stress Test（少数回で OK）
  4: 直近ログファイルの一覧表示
  0: 終了

選択してください (0-4):
```

### 各メニューの説明

#### 1. Health / Connectivity の取得

Commander API の `/commander/health` と `/commander/connectivity` を実行し、結果を表示します。

**表示内容:**
- Health Check 結果（status, commander 状態）
- Connectivity Check 結果（total_minis, available_minis, failed_minis）
- Mini タイプ別統計（Clarify, Commit, Judge, Other）
- Mini 詳細（最大10件）

#### 2. 単発 Relay テスト

テキストを入力して、単発の Relay テストを実行します。

**実行フロー:**
1. テスト用テキストを入力（Enter でデフォルトを使用可能）
2. Relay テストを実行
3. 結果を表示（status, resolved_at, used_strategy, selected_mini_ids, history）
4. エラーの場合は Recovery Suggestion も表示

#### 3. 簡易 Stress Test

少数回（デフォルト5回）の Relay テストを連続実行します。

**実行フロー:**
1. テスト回数を入力
2. 連続で Relay テストを実行
3. 成功/失敗の統計と解決レベル分布を表示

#### 4. 直近ログファイルの一覧表示

`logs/` と `reports/` ディレクトリの直近のログファイルを表示します。

**表示内容:**
- ファイル名
- ファイルサイズ
- 更新日時

## 表示フォーマット

標準ライブラリのみを使用した簡易な表形式で表示されます。

**例:**

```
【Mini 詳細】
  Mini ID              | Status  | OK Count | Total Count
  -------------------- | ------- | -------- | -----------
  mini_clarify_001     | ok      | 3        | 3
  mini_commit_001      | ok      | 3        | 3
```

## 注意事項

- Windows 環境（Python 3.13）前提で動作します
- 標準ライブラリのみを使用しています（`requests` は必要）
- Commander API が起動している必要があります

## トラブルシューティング

### 接続エラーが発生する場合

1. Commander API が起動しているか確認
   ```bash
   # 別ターミナルで確認
   curl http://127.0.0.1:8200/commander/health
   ```

2. ベースURLが正しいか確認
   ```bash
   python tools/nostall_dashboard_cli.py --base-url http://127.0.0.1:8200/commander
   ```

### 画面が正しく表示されない場合

Windows のコマンドプロンプトまたは PowerShell を使用してください。














