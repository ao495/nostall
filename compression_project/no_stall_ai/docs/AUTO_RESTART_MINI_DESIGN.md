# AutoRestartMini 設計書

## 概要

AutoRestartMiniは、Commander APIの自動再起動・ポート監視・健康チェックを行うシステムです。

## 機能

### 1. ポート状態チェック (`check_port_status`)
- 指定ポートが開いているかチェック
- プロセス情報を取得

### 2. 健康チェック (`check_commander_health`)
- Commander APIの`/health`エンドポイントにアクセス
- 応答時間を測定
- タイムアウト・接続エラーを検出

### 3. プロセス検索 (`find_commander_process`)
- ポートからプロセスを検索
- uvicornプロセスを検索

### 4. Commander停止 (`stop_commander`)
- プロセスを検索して停止
- 強制停止オプション（`force=True`）
- Windows/Unix対応

### 5. Commander起動 (`start_commander`)
- バックグラウンドで起動
- 健康チェックを待機
- プロセスIDを返す

### 6. Commander再起動 (`restart_commander`)
- 停止→起動→健康チェックの一連の流れ
- 再起動履歴を記録

### 7. 状態取得 (`get_status`)
- ポート状態、健康状態、プロセス情報を取得
- 再起動履歴を表示

## APIエンドポイント

### POST `/api/factory/restart-commander`
Commander APIを再起動

**パラメータ:**
- `force` (bool, オプション): 強制停止するか（デフォルト: False）
- `wait_for_health` (bool, オプション): 健康チェックを待つか（デフォルト: True）

**レスポンス:**
```json
{
  "status": "completed",
  "restart_id": "restart_1234567890",
  "stop_result": {...},
  "start_result": {...},
  "health_status": {...},
  "execution_time_ms": 1234.5,
  "completed_at": "2025-12-14T..."
}
```

### GET `/api/factory/restart-status`
AutoRestartMiniの状態を取得

**レスポンス:**
```json
{
  "status": "ok",
  "commander_port": 8000,
  "port_status": {...},
  "health": {...},
  "process_info": {...},
  "restart_count": 5,
  "last_restart": {...}
}
```

## 使用例

### Pythonから直接使用
```python
from no_stall.factory.auto_restart_mini import AutoRestartMini

restart_mini = AutoRestartMini(
    commander_port=8000,
    commander_host="0.0.0.0",
    base_dir="."
)

# 再起動
result = restart_mini.restart_commander()
print(result)
```

### API経由で使用
```bash
# 再起動
curl -X POST "http://localhost:8000/api/factory/restart-commander?force=false&wait_for_health=true"

# 状態確認
curl "http://localhost:8000/api/factory/restart-status"
```

## 将来の拡張

- SelfTestMiniとの連携（再起動→テスト→ログ）
- LoopHealMiniとの統合（自己修復ループ）
- MetaMonitorMiniからの自動トリガー



