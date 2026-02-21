# NoStall Tools 使用ガイド

## 概要

`tools/` ディレクトリには、NoStall システムの開発・検証・運用を支援するツールが含まれています。

## ツール一覧

### 1. `run_all.py` - フルオーケストレータ

Hub / Commander の起動からテストまでを1コマンドで全自動実行します。

**使用方法:**

```powershell
# 基本的な使い方
python tools/run_all.py

# Stress Test も実行
python tools/run_all.py --run-stress

# テスト終了後もプロセスを保持
python tools/run_all.py --keep-alive

# カスタムポートで実行
python tools/run_all.py --hub-port 8100 --cmd-port 8200
```

**機能:**
- Hub API の自動起動
- Commander API の自動起動
- Health / Connectivity チェック
- 簡易 Relay テスト（3回）
- オプションで Stress Test Runner 実行
- 実行結果のサマリー表示

### 2. `nostall_validator.py` - 総合診断ツール

NoStall 全体の状態をチェックし、スコアリング付きの総合診断レポートを出力します。

**使用方法:**

```powershell
# デフォルト設定で実行
python tools/nostall_validator.py

# カスタム設定で実行
python tools/nostall_validator.py --host 127.0.0.1 --cmd-port 8200 --hub-port 8100
```

**チェック項目:**
- Commander Health チェック
- Connectivity チェック（total_minis, available_minis, failed_minis）
- Relay テスト（3回実行）
- レスポンス時間の計測

**スコアリング:**
- ベース 100点から減点方式
- Commander health 失敗 → -50
- Connectivity 失敗 → -30
- failed_minis > 0 → -10
- Relay 成功率 < 100% → -20
- レイテンシ平均が 2秒超え → -10

**出力例:**

```
=== NoStall Auto Validation ===
[OK] Commander health
[OK] Connectivity (3/3 minis, 0 failed)
[OK] Relay (3/3 succeeded, avg 0.52s)
--------------------------------
TOTAL SCORE: 96 / 100  ✅ Stable
```

### 3. `nostall_log_analyzer.py` - ログ解析ツール

既存ログから統計と改善提案を出力します。

**使用方法:**

```powershell
# デフォルトログディレクトリから解析
python tools/nostall_log_analyzer.py

# カスタムログディレクトリを指定
python tools/nostall_log_analyzer.py --log-dir tests/logs --log-dir logs
```

**解析対象:**
- `tests/logs/` 以下の `*.json`, `*.jsonl`, `*.csv`
- `logs/` 以下の `*.json`, `*.jsonl`, `*.csv`
- `no_stall_ai/no_stall/reports/` 以下の `*.jsonl`, `*.json`

**出力内容:**
- 全体の件数 / 成功数 / 失敗数
- status 別カウント（ok, error, timeout など）
- 簡易レイテンシ統計（平均 / 最大）
- エラータイプのTOP3
- 改善提案

**出力例:**

```
=== NoStall Log Analyzer ===
対象ログディレクトリ:
  - tests/logs

[集計結果]
- 総イベント数: 240
- 成功: 228 (95.0%)
- 失敗: 12 (5.0%)

[エラーTOP3]
1) timeout: 7 件
2) connection_error: 3 件
3) mini_unavailable: 2 件

[レイテンシ]
- 平均: 0.82s
- 最大: 3.41s

[改善提案]
- timeout 系エラーが 7 件 → API側 or ネットワーク負荷を疑う
- 全体成功率 95% → PoC 用には許容範囲だが、商用利用を見据えるなら 98%以上を目標にチューニング推奨
```

### 4. `nostall_dashboard_cli.py` - CLI ダッシュボード

開発者向けの対話型 CLI ダッシュボードです。

**使用方法:**

```powershell
# デフォルト設定で起動
python tools/nostall_dashboard_cli.py

# カスタムベースURLで起動
python tools/nostall_dashboard_cli.py --base-url http://localhost:8200/commander
```

**メニュー:**
1. Health / Connectivity の取得
2. 単発 Relay テスト（テキスト入力 → 結果表示）
3. 簡易 Stress Test（少数回で OK）
4. 直近ログファイルの一覧表示
5. Auto Validator を実行（新規追加）
6. Log Analyzer を実行（新規追加）
0. 終了

## ツール間の連携

### 推奨ワークフロー

1. **初期セットアップ・動作確認:**
   ```powershell
   python tools/run_all.py --run-stress
   ```

2. **定期的な状態確認:**
   ```powershell
   python tools/nostall_validator.py
   ```

3. **ログ解析・改善提案:**
   ```powershell
   python tools/nostall_log_analyzer.py
   ```

4. **対話型操作:**
   ```powershell
   python tools/nostall_dashboard_cli.py
   ```

## 注意事項

- すべてのツールは Windows / Python 3.13 環境で動作します
- 標準ライブラリ + `requests` のみを使用しています
- Hub / Commander が起動していない場合、適切なエラーメッセージを表示して終了します
- 各ツールは単体で実行可能です

## トラブルシューティング

### 接続エラーが発生する場合

1. Hub / Commander が起動しているか確認
   ```powershell
   python tools/run_all.py
   ```

2. ポートが正しいか確認
   ```powershell
   python tools/nostall_validator.py --cmd-port 8200 --hub-port 8100
   ```

### ログが見つからない場合

`nostall_log_analyzer.py` は、ログファイルが見つからない場合でもエラーで終了せず、警告を表示して終了します。

### プロセスが終了しない場合

`run_all.py` で `--keep-alive` オプションを使用している場合、Enter キーを押すまでプロセスが保持されます。














