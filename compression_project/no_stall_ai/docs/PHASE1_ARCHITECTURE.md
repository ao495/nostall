# Phase 1: Factory Layer 安定基盤アーキテクチャ

## 概要

Phase 1では、NoStall Factoryが「24時間無人で稼働できる工場」として動作するための基盤を構築しました。

**完了日**: 2025-01-XX  
**目的**: 止まらず、詰まらず、継続的に回る工場の維持

---

## アーキテクチャ全体図

```
┌─────────────────────────────────────────────────────────────┐
│                    NoStall Factory Layer                     │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│  ┌──────────────────────────────────────────────────────┐  │
│  │           FactoryHub (統合管理コア)                    │  │
│  │  - 状態管理 / コンポーネント統合                       │  │
│  │  - LoopHeal / Batch / WatchDog の調整                 │  │
│  └──────────────────────────────────────────────────────┘  │
│              │              │              │                │
│      ┌───────┴──────┐ ┌────┴────┐ ┌──────┴───────┐        │
│      │              │ │          │ │              │        │
│  ┌───▼───┐    ┌────▼─────┐ │ ┌──▼──┐     ┌─────▼─────┐  │
│  │LoopHeal│    │Batch     │ │ │Watch│     │Config     │  │
│  │Mini    │    │Optimizer │ │ │Dog  │     │Manager    │  │
│  └───┬───┘    └────┬─────┘ │ └──┬──┘     └─────┬─────┘  │
│      │              │        │    │              │         │
│      │              │        │    │              │         │
│  ┌───▼──────────────▼────────▼────▼──────────────▼──────┐ │
│  │            FactoryScheduler (永続化)                   │ │
│  │  - SQLite JobStore                                     │ │
│  │  - ジョブ自動復元                                       │ │
│  └───────────────────────────────────────────────────────┘ │
│              │                                              │
│  ┌───────────▼──────────────────────────────────────────┐ │
│  │  LogRotator (ログ管理)                                │ │
│  │  - 日別ディレクトリ整理                                │ │
│  │  - gzip圧縮                                           │ │
│  │  - 集約ログ生成                                        │ │
│  └───────────────────────────────────────────────────────┘ │
│                                                               │
└─────────────────────────────────────────────────────────────┘
                    │
                    ▼
         ┌──────────────────┐
         │  Commander API   │
         │  AutoRestartMini │
         └──────────────────┘
```

---

## 主要コンポーネント

### 1. FactoryHub

**責務**: Factory Layer全体の統合管理

**主要機能**:
- LoopHeal / Batch / WatchDog / ConfigManager の初期化・管理
- 各コンポーネント間の調整
- 状態の一元管理

**キーメソッド**:
- `run_loop_heal()` - PDCAループ実行
- `get_batch_system()` - BatchOptimizer取得
- `start_watchdog_monitoring()` - 監視開始
- `reload_config()` - 設定再読み込み

---

### 2. FactoryScheduler（永続化対応）

**責務**: 定期タスクのスケジュール管理

**実装内容**:
- APScheduler + SQLAlchemyJobStore (SQLite)
- 再起動後もジョブが自動復元
- LoopHeal自動実行、ログローテーションの定期実行

**主要ジョブ**:
- `loop_heal_auto` - LoopHealの定期実行
- `log_rotation` - ログローテーション（毎日3:00 UTC）

**データ保存場所**: `data/scheduler/scheduler_jobs.sqlite`

---

### 3. LoopHealMini

**責務**: PDCA自動化ループ（Plan → Do → Check → Act）

**動作フロー**:
1. テスト実行（SelfTestMini）
2. 結果分析・改善プラン生成（AutoHealMini）
3. 改善実行
4. 検証・ELO更新
5. 繰り返し（最大反復回数まで）

**BatchOptimizer連携**:
- LoopHeal完了時にメトリクスを自動送信
- Success Rate / Execution Time / ELO Variance

---

### 4. WatchDogMini

**責務**: Factory Layer全体の監視・自動復旧

**監視対象**:
- **Scheduler**: ジョブ一覧取得可否
- **FactoryHub**: `get_dashboard_data()` 応答
- **Commander**: HTTP `/health` エンドポイント

**復旧アクション**:
- Commander異常 → AutoRestartMiniで再起動
- FactoryHub異常 → LoopHeal実行（自己改善）
- Scheduler異常 → ログ記録（手動介入）

**監視間隔**: 60秒（デフォルト）  
**連続失敗閾値**: 3回

---

### 5. LogRotator

**責務**: ログファイルの整理・圧縮・集約

**処理内容**:
- 日別ディレクトリへの整理（`YYYY-MM-DD/`）
- 1日以上経過したJSONをgzip圧縮
- 集約ログ生成（`summaries/summary_YYYY-MM-DD.json`）

**ログディレクトリ**:
- `logs/factory_tests/` - LoopHealログ
- `logs/factory_batch/` - BatchOptimizerログ

**実行タイミング**: 毎日3:00 UTC（Scheduler経由）

---

### 6. ConfigManager

**責務**: 設定ファイルの管理・動的更新

**対応形式**: YAML / JSON（YAML優先）

**管理パラメータ**:
- WatchDog: 監視間隔、失敗閾値、自動復旧ON/OFF
- LoopHeal: 実行間隔、最大反復回数
- Scheduler: LoopHeal自動実行、ログローテーション時刻
- Log Rotation: 圧縮基準日、削除基準日

**再起動不要**: `POST /api/factory/config/reload` で即時反映

---

## データフロー

### LoopHeal → BatchOptimizer 連携

```
LoopHeal実行完了
    ↓
メトリクス計算（success_rate, avg_time, elo_variance）
    ↓
BatchOptimizer.record_metrics()
    ↓
パラメータ最適化（batch_size, interval_seconds）
    ↓
次回バッチ実行時に反映
```

### WatchDog → 復旧アクション

```
定期チェック（60秒間隔）
    ↓
各サービス健康状態確認
    ↓
異常検知（連続3回失敗）
    ↓
復旧アクション実行
    ├─ Commander → 再起動
    ├─ FactoryHub → LoopHeal実行
    └─ Scheduler → ログ記録
```

### ログローテーション

```
毎日3:00 UTC実行
    ↓
前日のログを日別ディレクトリへ移動
    ↓
1日以上経過したJSONをgzip圧縮
    ↓
集約ログ生成（summaries/）
```

---

## 依存関係

### 外部パッケージ
- `apscheduler>=3.10` - タスクスケジューリング
- `sqlalchemy>=2.0` - Job Store永続化
- `pyyaml>=6.0` - YAML設定ファイル

### 内部依存
- FactoryHub ← LoopHealMini, BatchOptimizer, WatchDogMini, ConfigManager
- FactoryScheduler ← FactoryHub
- WatchDogMini ← FactoryHub, AutoRestartMini
- LogRotator ← FactoryHub

---

## 設定ファイル構造

### `config.yaml`（推奨）

```yaml
factory:
  watchdog:
    enabled: true
    check_interval_seconds: 60.0
    consecutive_failures_threshold: 3
    enable_auto_recovery: true
  
  loop_heal:
    auto_enabled: false
    interval_seconds: 300
    max_iterations: 3
    skip_tests: false
  
  scheduler:
    loop_heal_auto:
      enabled: false
      interval_seconds: 300
    log_rotation:
      enabled: true
      hour: 3
      minute: 0
      timezone: "UTC"
  
  log_rotation:
    days_before_compress: 1
    days_before_delete: null
```

---

## API エンドポイント

### Factory Layer

- `GET /api/factory/dashboard` - ダッシュボードデータ
- `POST /api/factory/loop-heal` - LoopHeal実行
- `GET /api/factory/batch/status` - BatchOptimizer状態
- `GET /api/factory/watchdog/status` - WatchDog監視状態
- `POST /api/factory/config/reload` - 設定再読み込み
- `GET /api/factory/config/status` - 設定状態
- `GET /api/factory/scheduler/jobs` - スケジュール済みジョブ一覧

---

## 永続化データ

### SQLite データベース

- **`data/scheduler/scheduler_jobs.sqlite`**
  - APScheduler Job Store
  - 登録済みジョブ情報（永続化）

### ログファイル

- **`logs/factory_tests/YYYY-MM-DD/`** - LoopHealログ
- **`logs/factory_tests/summaries/`** - 集約ログ
- **`logs/factory_batch/YYYY-MM-DD/`** - Batchログ

---

## 動作確認チェックリスト

### 基本動作

- [ ] FactoryHub初期化成功
- [ ] LoopHeal実行成功
- [ ] BatchOptimizer動作確認
- [ ] WatchDog監視開始
- [ ] 設定ファイル読み込み

### 永続化

- [ ] Schedulerジョブ登録
- [ ] サーバー再起動
- [ ] ジョブ自動復元確認

### ログ管理

- [ ] ログファイル生成
- [ ] ログローテーション実行
- [ ] 日別ディレクトリ整理
- [ ] gzip圧縮確認
- [ ] 集約ログ生成

### 監視・復旧

- [ ] WatchDog定期チェック動作
- [ ] Commander異常検知
- [ ] 自動再起動動作
- [ ] LoopHeal復旧動作

### 設定管理

- [ ] 設定ファイル読み込み
- [ ] パラメータ変更
- [ ] Config Reload実行
- [ ] 設定反映確認

---

## Phase 1 完了基準

✅ **スケジューラ永続化**: SQLite Job Store実装  
✅ **ログ圧縮＋ローテーション**: 日別整理・自動圧縮  
✅ **Recovery Loop**: WatchDogMini実装  
✅ **設定リロード**: ConfigManager実装  

---

## 次のステップ（Phase 2）

### Phase 2-1: 探索モード
- safe / aggressive / hybrid モード
- LoopHealの性格切り替え
- 失敗許容度の動的変更

### Phase 2-2: 経験記憶
- WatchDog / LoopHeal ログを Pattern Registry へ
- 「過去に効いた復旧」を学習
- メタ学習の統合

---

**最終更新**: 2025-01-XX


