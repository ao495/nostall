# logrun.py - コマンド実行ロガー（最小版）

## 概要

コマンドを1つ実行し、結果をJSONログに記録するだけのシンプルなCLIツール。

## 処理フロー

```
入力: コマンド文字列
  ↓
[実行]
  ↓
exit_code == 0?
  ├─ YES → status = "success"
  └─ NO  → status = "error"
  ↓
[ログレコード構築]
  ├─ run_id (UUID)
  ├─ command
  ├─ status
  ├─ exit_code
  ├─ error_type (例外時のみ)
  ├─ started_at (ISO8601)
  └─ ended_at (ISO8601)
  ↓
[保存]
  ├─ logs/logrun/{run_id}.json
  └─ 標準出力にも出力
  ↓
[終了]
  └─ sys.exit(exit_code)
```

## 設計思想

- **判断は1個だけ**: `exit_code == 0` のみ
- **状態を残す**: JSONログで永続化
- **後段に接続可能**: 終了コードをそのまま返す
- **拡張可能**: 後でLLM/NoStall/CIに組み込める

## 使い方

```bash
python logrun.py "your_command_here"
```

例:

```bash
python logrun.py "ls -la"
python logrun.py "python -m pytest tests/"
python logrun.py "git push origin main"
```

## 出力

### 標準出力

実行結果のJSONが標準出力に表示されます。

### ログファイル

`logs/logrun/{run_id}.json` にログが保存されます。

ログ形式:

```json
{
  "run_id": "uuid",
  "command": "your_command_here",
  "status": "success | error",
  "exit_code": 0,
  "error_type": "PermissionError | None",
  "started_at": "2025-12-16T12:34:56.789+00:00",
  "ended_at": "2025-12-16T12:34:57.123+00:00"
}
```

## 終了コード

元のコマンドの終了コードをそのまま返します。

- `0`: 成功
- `非0`: エラー

## 特徴

- ✅ 標準ライブラリのみ（依存なし）
- ✅ シンプル（if文は1個だけ）
- ✅ 状態が残る（JSONログ）
- ✅ 後でLLM/NoStallに接続可能

## 将来の拡張候補

- ログを人間向けに整形
- エラー時だけイベント化
- LLM/NoStallとの連携

