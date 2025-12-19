# NoStall Judge CLI

❌ Your automation stopped with an error,
but you don't know if it's really fatal?

This CLI analyzes your execution logs and decides
whether your process should stop or safely continue.

**実行はあなたのツールのまま。判断だけ、NoStallが安定させます。**

> **NoStall Judge は、決定を奪わない**

既存のCLIやCIを変えずに使えます。既存のワークフローに追加するだけで、判断の安定性が向上します。

## 概要

ログを食わせると「次どうするか」だけ返すCLI。実行・修復・生成は一切しません。すべての判断は「助言」であり、最終決定権は常にユーザーにあります。

## 判断パターン（助言）

NoStall Judgeは以下の4つの判断を返します。これらは**助言**であり、最終決定はユーザーが行います。

- **observe**（様子見）: 安定している。単発失敗の可能性。→ **あなたが判断**: 何もしない、または手動で再実行
- **retry**（再実行推奨）: 成功率50%以上。もう一回やる価値あり。→ **あなたが判断**: 再実行する、または様子を見る
- **switch_tool**（ツール切替推奨）: 失敗が続いている。別CLIへの切替を検討。→ **あなたが判断**: 別ツールに切替、または設定を見直す
- **stop**（人間判断が必要）: 異常パターン。確認が必要。→ **あなたが判断**: 詳細を調査、またはサポートに相談

## When should you use this?

- Your batch / CI must not stop
- You got a scary error message
- You want to decide before fixing anything
- You need to automate error judgment without changing your workflow

## 使い方（3行）

```bash
# 1. JSONLファイルを用意（logrun.pyで生成）
# 2. judge.pyで判断を取得
python judge.py logs/logrun_bundled.jsonl

# 3. 出力された判断（observe/retry/switch_tool/stop）を参考に、あなたが決定
```

## ライセンス

### ライセンスファイルの配置

ライセンスファイルを `~/.nostall_license` に配置してください。

```json
{
  "license_key": "your-license-key",
  "issued_at": "2025-12-16",
  "expires_at": "2026-01-16",
  "max_judgments_per_month": 5000
}
```

### ライセンスなしの場合

ライセンスファイルがない場合は、エラーメッセージを表示して終了コード2で終了します。

## 出力例

```json
{
  "decision": "observe",
  "reason": "直近10回中8回成功。安定しています。単発失敗の可能性が高いです。",
  "confidence": 0.8,
  "metrics": {
    "success_rate": 0.8,
    "error_type": "none",
    "error_rate": 0.2
  }
}
```

## 入力形式

`logrun.py`で生成したJSONL形式：

```json
{"run_id": "xxx", "command": "echo hello", "status": "success", "exit_code": 0, "error_type": null, "started_at": "2025-12-16T12:34:56+00:00", "ended_at": "2025-12-16T12:34:57+00:00"}
{"run_id": "yyy", "command": "echo hello", "status": "error", "exit_code": 1, "error_type": null, "started_at": "2025-12-16T12:35:00+00:00", "ended_at": "2025-12-16T12:35:01+00:00"}
```

## 判断ロジック（シンプル版）

- 直近10件の成功率を分析
- 成功率80%以上 → `observe`
- 成功率50-80% → `retry`
- 成功率50%未満 かつ エラー率70%以上 → `switch_tool`
- その他 → `stop`

## 終了コード

- `0`: observe または retry（正常）
- `1`: switch_tool または stop（注意喚起）、または判断エラー
- `2`: ライセンスエラー（ライセンスなし、期限切れ、使用上限）
- `3`: 入力エラー（ファイルなし、ログが空、JSONL解析失敗）

## 使用回数管理

使用回数は `~/.nostall_usage.json` に保存されます。

### 月次リセット

月次リセットは、新しい月の初回実行時に自動的に行われます。前月のデータは自動的に削除され、現在の月と前月のみが保持されます。

手動でのリセット機能は提供していません。必要に応じて `~/.nostall_usage.json` を直接編集してください。

### 使用回数ファイル形式

```json
{
  "2025-12": 123,
  "2025-11": 456
}
```

### 壊れたログファイルの扱い

入力JSONLファイルが空または壊れている場合、エラー（exit 3）を返します。この場合、`logrun.py` を使用して新しいログを生成してください。

## 特徴

- ✅ 判断だけ（実行・修復・生成なし）
- ✅ シンプル（統計ベースのみ）
- ✅ 主導権は常にユーザー側
- ✅ 標準入力/出力対応（パイプ可能）
- ✅ 完全ローカル（オフライン可）
- ✅ 月次使用回数制限

## エラーハンドリング

- **静かに失敗**: stderrに1行のみ出力
- **終了コードで状態を伝える**: シェルスクリプトから使える
- **詳細はREADME**: エラー詳細はここを参照

## FAQ

### Q: オフラインで使えますか？

A: はい、完全オフラインで動作します。ライセンスファイルは初回のみオンラインで取得し、以降は完全にオフラインで使用可能です。

### Q: 既存のCI/CDパイプラインを変更する必要がありますか？

A: いいえ。既存のワークフローに `logrun.py` → `judge.py` を追加するだけです。既存のコマンドやスクリプトは一切変更する必要がありません。

### Q: 判断を無視できますか？

A: はい。NoStall Judgeは助言を返すだけで、強制力はありません。すべての判断はユーザーが最終決定します。

## 将来の拡張候補

- より高度な判断ロジック（オプション）
- LLM連携（オプション）
- オンラインライセンス取得（初回のみ）

---

## Optional Paid Version (License Guard CLI)

An optional helper tool is available on Gumroad for those who want lightweight automated decision assistance.

- **Price**: ¥300 (one-time)
- **Platform**: Gumroad
- **Details & Purchase**: https://kuroneko74.gumroad.com/l/pwpvo

*This tool provides decision advice based on your CLI logs — it does NOT modify your workflows.*
