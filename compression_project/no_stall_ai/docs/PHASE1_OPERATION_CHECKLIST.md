# Phase 1 運用確認チェックリスト

## 目的

Phase 1で実装した機能が「現実の時間」で本当に耐えるかを確認する。

---

## 準備

### 1. 環境確認

- [ ] 依存パッケージがインストール済み
  ```bash
  pip install -r requirements.txt
  ```
- [ ] `config.yaml` が存在する（または `config.json`）
- [ ] データディレクトリが作成可能
  - `data/scheduler/`
  - `logs/factory_tests/`
  - `logs/factory_batch/`

---

## 基本動作確認（約10分）

### FactoryHub 初期化

- [ ] FactoryHub インスタンス作成成功
- [ ] すべてのMini初期化成功
- [ ] エラーログなし

```python
from no_stall.factory.factory_hub import FactoryHub

factory_hub = FactoryHub(base_dir=".")
print("✅ FactoryHub initialized")
```

### LoopHeal 手動実行

- [ ] LoopHeal実行成功
- [ ] テスト結果が返る
- [ ] ログファイル生成確認

```python
result = factory_hub.run_loop_heal(max_iterations=1)
print(f"Status: {result.get('status')}")
print(f"Success Rate: {result.get('success_rate', 0)}%")
```

### BatchOptimizer 状態確認

- [ ] BatchOptimizer初期化成功
- [ ] メトリクス取得可能

```python
status = factory_hub.get_optimizer_status()
print(status)
```

---

## 永続化確認（約5分）

### Scheduler ジョブ登録

- [ ] LoopHeal自動実行ジョブ登録
- [ ] ログローテーションジョブ登録

```python
from no_stall.factory.scheduler import FactoryScheduler

scheduler = FactoryScheduler(factory_hub=factory_hub, base_dir=".")
scheduler.schedule_loop_heal_auto(interval_seconds=300)
scheduler.schedule_log_rotation(hour=3, minute=0)

jobs = scheduler.get_scheduled_jobs()
print(f"Registered jobs: {[job['id'] for job in jobs]}")
```

### 再起動テスト

1. ジョブを登録
2. サーバーを完全停止
3. 再起動
4. ジョブが自動復元されているか確認

```python
# 再起動後
jobs = scheduler.get_scheduled_jobs()
assert len(jobs) > 0, "Jobs should be restored after restart"
print("✅ Jobs restored successfully")
```

**確認ポイント**:
- [ ] `loop_heal_auto` ジョブが復元されている
- [ ] `log_rotation` ジョブが復元されている
- [ ] `next_run_time` が未来の時刻になっている

---

## ログ管理確認（約10分）

### ログ生成確認

- [ ] LoopHeal実行でログファイル生成
- [ ] ログパス: `logs/factory_tests/`

```python
result = factory_hub.run_loop_heal(max_iterations=1)
# ログファイルを確認
import os
log_dir = "logs/factory_tests"
if os.path.exists(log_dir):
    files = os.listdir(log_dir)
    print(f"Log files: {files}")
```

### ログローテーション手動実行

- [ ] 日別ディレクトリに整理される
- [ ] 古いログが圧縮される（`.json.gz`）

```python
# 昨日の日付でテスト
from datetime import datetime, timedelta, timezone

yesterday = datetime.now(timezone.utc) - timedelta(days=1)
result = factory_hub.rotate_logs(target_date=yesterday)

print(f"Compressed: {len(result.get('compressed_files', []))}")
print(f"Moved: {len(result.get('moved_files', []))}")
```

**確認ポイント**:
- [ ] `YYYY-MM-DD/` ディレクトリが作成されている
- [ ] JSONファイルが移動されている
- [ ] `.json.gz` ファイルが生成されている（古いログ）

### 集約ログ確認

- [ ] `summaries/summary_YYYY-MM-DD.json` が生成されている

```python
summary_dir = "logs/factory_tests/summaries"
if os.path.exists(summary_dir):
    summaries = os.listdir(summary_dir)
    print(f"Summaries: {summaries}")
```

---

## WatchDog 監視確認（約15分）

### 監視開始

- [ ] WatchDog監視が開始される
- [ ] バックグラウンドスレッドが動作している

```python
result = factory_hub.start_watchdog_monitoring()
print(f"Status: {result.get('status')}")

status = factory_hub.get_watchdog_status()
print(f"Monitoring enabled: {status.get('monitoring_enabled')}")
print(f"Total checks: {status.get('total_checks', 0)}")
```

### 監視状態確認

- [ ] 各サービスがチェックされている
- [ ] 失敗カウントが0

```python
status = factory_hub.get_watchdog_status()
recent_checks = status.get('recent_checks', [])
if recent_checks:
    last_check = recent_checks[-1]
    print(f"Last check: {last_check.get('overall_status')}")
    print(f"Scheduler: {last_check.get('scheduler', {}).get('status')}")
    print(f"FactoryHub: {last_check.get('factory_hub', {}).get('status')}")
    print(f"Commander: {last_check.get('commander', {}).get('status')}")
```

### 異常検知テスト（推奨）

**注意**: このテストは実際にCommanderを停止するため、慎重に実行してください。

1. WatchDog監視を開始
2. Commanderを意図的に停止
   ```powershell
   # Windows
   taskkill /F /IM python.exe
   ```
3. 60秒 × 3回 = 約3分待機
4. WatchDogが異常を検知しているか確認
5. 自動再起動が動作しているか確認

```python
# 3分後
status = factory_hub.get_watchdog_status()
failure_counts = status.get('failure_counts', {})
print(f"Failure counts: {failure_counts}")

recovery_history = status.get('recovery_history', [])
if recovery_history:
    print("✅ Recovery actions triggered")
    for recovery in recovery_history:
        print(f"  - {recovery.get('service')}: {recovery.get('action')}")
```

**確認ポイント**:
- [ ] `commander` の失敗カウントが増加している
- [ ] 復旧アクションが実行されている
- [ ] Commanderが再起動されている

---

## Config Reload 確認（約5分）

### 設定読み込み

- [ ] 設定ファイルが読み込まれる
- [ ] デフォルト設定とマージされている

```python
status = factory_hub.get_config_status()
print(f"Config file: {status.get('config_file')}")
print(f"Config loaded at: {status.get('config_loaded_at')}")
print(f"Factory config: {status.get('factory_config')}")
```

### 設定変更とリロード

1. `config.yaml` を編集（例: WatchDogの監視間隔を変更）
2. Config Reloadを実行
3. 変更が反映されているか確認

```python
# config.yaml を編集後
result = factory_hub.reload_config()
print(f"Status: {result.get('status')}")
print(f"Applied changes: {result.get('applied_changes')}")

# WatchDog状態を確認
watchdog_status = factory_hub.get_watchdog_status()
print(f"Check interval: {watchdog_status.get('check_interval_seconds')}")
```

**確認ポイント**:
- [ ] リロード成功（`status: "ok"`）
- [ ] `applied_changes` に変更が記録されている
- [ ] 実際のパラメータが更新されている
- [ ] **再起動不要**で反映されている

---

## 長時間稼働テスト（推奨：数時間〜24時間）

### 放置稼働

- [ ] サーバーを起動したまま放置
- [ ] 定期的に状態を確認
- [ ] エラーログが増えていないか確認

**確認間隔**: 1時間ごと

**確認項目**:
- LoopHealが正常に実行されているか
- WatchDogが正常に監視しているか
- ログが正常に生成されているか
- メモリリークがないか
- エラーログが増えていないか

### ログローテーション自動実行確認

- [ ] 毎日3:00 UTCに自動実行されるか確認
- [ ] 翌日に日別ディレクトリが整理されているか確認

**確認方法**:
```python
# 翌日
import os
from pathlib import Path

log_dir = Path("logs/factory_tests")
date_dirs = [d for d in log_dir.iterdir() if d.is_dir() and len(d.name) == 10]
print(f"Date directories: {[d.name for d in date_dirs]}")

compressed_files = list(log_dir.rglob("*.json.gz"))
print(f"Compressed files: {len(compressed_files)}")
```

---

## 問題が発生した場合

### よくある問題

1. **Schedulerジョブが復元されない**
   - `data/scheduler/scheduler_jobs.sqlite` が存在するか確認
   - SQLAlchemyがインストールされているか確認

2. **WatchDogが監視を開始しない**
   - バックグラウンドスレッドが正常に起動しているか確認
   - `monitoring_enabled` フラグを確認

3. **ログローテーションが動作しない**
   - スケジューラーにジョブが登録されているか確認
   - ログディレクトリの権限を確認

4. **Config Reloadで変更が反映されない**
   - `applied_changes` を確認
   - 設定ファイルの構文エラーを確認

### ログ確認

```python
import logging

logging.basicConfig(level=logging.INFO)
# エラーログを確認
```

---

## 完了基準

✅ すべての基本動作確認が成功  
✅ 永続化が動作している  
✅ ログ管理が正常に動作している  
✅ WatchDogが監視・復旧を実行している  
✅ Config Reloadが動作している  
✅ 長時間稼働テストで問題が発生していない  

---

**作成日**: 2025-01-XX


