# Phase 2: 探索モード設計

## 概要

探索モードは、LoopHealとBatchOptimizerの「性格」を切り替える機能です。
安定性と成長速度のバランスを動的に調整することで、状況に応じた最適な探索を実現します。

---

## 設計思想

### 基本コンセプト

**「全探索を一律に動かすのではなく、状況に応じて性格を変える」**

- **Safe Mode**: 安定性重視（成功率を最優先）
- **Aggressive Mode**: 成長重視（失敗を許容して探索）
- **Hybrid Mode**: 状況判断で自動切替

---

## パラメータ設計

### Safe Mode（安定重視）

**目標**: 成功率を維持し、ELOを下げない

| パラメータ | 値 | 説明 |
|-----------|-----|------|
| `loop_heal.max_iterations` | 1-2 | 反復回数を抑制 |
| `loop_heal.interval_seconds` | 600 (10分) | 実行間隔を長く |
| `batch_optimizer.learning_rate` | 0.01 | 学習率を下げる |
| `batch_optimizer.exploration_rate` | 0.1 | 探索率を下げる |
| `watchdog.failure_threshold` | 5 | 失敗許容度を上げる |
| `elo_change_tolerance` | -10.0 | ELO低下許容度（小さめ） |

**使用シナリオ**:
- 本番環境
- 重要なタスク実行中
- ELOが低下傾向
- システムが不安定

---

### Aggressive Mode（成長重視）

**目標**: 積極的に探索し、パフォーマンス向上を狙う

| パラメータ | 値 | 説明 |
|-----------|-----|------|
| `loop_heal.max_iterations` | 5-10 | 反復回数を増やす |
| `loop_heal.interval_seconds` | 180 (3分) | 実行間隔を短く |
| `batch_optimizer.learning_rate` | 0.1 | 学習率を上げる |
| `batch_optimizer.exploration_rate` | 0.5 | 探索率を上げる |
| `watchdog.failure_threshold` | 2 | 失敗許容度を下げる |
| `elo_change_tolerance` | -50.0 | ELO低下許容度（大きめ） |

**使用シナリオ**:
- 開発・実験環境
- 新機能テスト
- システムが安定している
- パフォーマンス向上を優先

---

### Hybrid Mode（自動切替）

**目標**: 状況に応じてSafe/Aggressiveを自動切り替え

**切替ロジック**:

```
IF (直近N回の成功率 < 閾値) OR (ELO変動が負の傾向) OR (WatchDogエラー頻発):
    → Safe Mode に切替
ELSE IF (直近N回の成功率 > 閾値) AND (ELO変動が正の傾向) AND (システム安定):
    → Aggressive Mode に切替
ELSE:
    → 現在のモード維持
```

**パラメータ**:

| パラメータ | 値 | 説明 |
|-----------|-----|------|
| `success_rate_threshold` | 0.8 | 切替成功率閾値 |
| `elo_trend_window` | 10 | ELO傾向分析期間（回数） |
| `stability_check_window` | 5 | 安定性チェック期間（回数） |
| `mode_switch_cooldown` | 300 | モード切替クールダウン（秒） |

---

## 実装設計

### コンポーネント構成

```
┌─────────────────────────────────────┐
│      ExplorationModeManager          │
│  - 現在のモード管理                   │
│  - モード切替ロジック                 │
│  - パラメータ設定適用                 │
└─────────────────────────────────────┘
              │
    ┌─────────┼─────────┐
    │         │         │
┌───▼───┐ ┌──▼───┐ ┌──▼────┐
│ Safe  │ │Aggres│ │Hybrid │
│Mode   │ │sive  │ │Mode   │
│       │ │Mode  │ │       │
└───┬───┘ └──┬───┘ └───┬────┘
    │         │         │
    └─────────┼─────────┘
              │
    ┌─────────▼─────────┐
    │  ConfigManager    │
    │  (パラメータ適用)  │
    └───────────────────┘
```

### 統合ポイント

1. **LoopHealMini**
   - `max_iterations` をモードに応じて変更
   - `interval_seconds` をモードに応じて変更

2. **BatchOptimizer**
   - `learning_rate` をモードに応じて変更
   - `exploration_rate` をモードに応じて変更

3. **WatchDogMini**
   - `consecutive_failures_threshold` をモードに応じて変更

4. **ConfigManager**
   - モード設定を保存・読み込み
   - モード変更時にパラメータを動的更新

---

## API設計

### エンドポイント

```
POST /api/factory/exploration-mode/set
{
  "mode": "safe" | "aggressive" | "hybrid",
  "apply_immediately": true
}

GET /api/factory/exploration-mode/status
→ {
    "current_mode": "hybrid",
    "mode_history": [...],
    "parameters": {...}
  }

GET /api/factory/exploration-mode/metrics
→ {
    "success_rate_trend": [...],
    "elo_trend": [...],
    "stability_score": 0.85
  }
```

---

## 実装順序

### Phase 2-1: Safe / Aggressive モード

1. `ExplorationModeManager` クラス作成
2. パラメータ定義（Safe/Aggressive）
3. ConfigManager統合
4. FactoryHubメソッド追加
5. APIエンドポイント追加

### Phase 2-2: Hybrid モード

1. 切替ロジック実装
2. メトリクス分析機能
3. モード履歴管理
4. WatchDog連携（安定性監視）

---

## 設定ファイル拡張

### `config.yaml` への追加

```yaml
factory:
  exploration_mode:
    current_mode: "hybrid"  # safe | aggressive | hybrid
    safe:
      loop_heal_max_iterations: 2
      loop_heal_interval_seconds: 600
      batch_learning_rate: 0.01
      batch_exploration_rate: 0.1
      watchdog_failure_threshold: 5
      elo_change_tolerance: -10.0
    aggressive:
      loop_heal_max_iterations: 10
      loop_heal_interval_seconds: 180
      batch_learning_rate: 0.1
      batch_exploration_rate: 0.5
      watchdog_failure_threshold: 2
      elo_change_tolerance: -50.0
    hybrid:
      success_rate_threshold: 0.8
      elo_trend_window: 10
      stability_check_window: 5
      mode_switch_cooldown: 300
      initial_mode: "safe"  # 初期モード
```

---

## メトリクスと分析

### Hybrid Mode 切替判定に使用するメトリクス

1. **成功率トレンド**
   - 直近N回のLoopHeal成功率
   - 平均値と標準偏差

2. **ELO変動トレンド**
   - 直近N回のELO変動
   - 正の傾向/負の傾向判定

3. **安定性スコア**
   - WatchDogエラー頻度
   - Commander再起動頻度
   - システム応答時間

---

## 将来の拡張

### Phase 2-3: 適応的探索

- タスクタイプに応じたモード選択
- 時間帯による自動調整（夜間→Safe、昼間→Aggressive）
- ユーザー優先度による動的調整

---

**作成日**: 2025-01-XX  
**次回更新**: Phase 2実装開始時


