# AutoHealMini-C (Meta-Recovery AI) 設計書

## 概要

AutoHealMini-Cは、Commanderと協調してシステム全体の復旧を行うメタレベルの自己修復AIです。

## アーキテクチャ

```
Commander (統合監視)
    ↓
AutoHealMini-C (メタ復旧AI)
    ├── C-1: Commander協調復旧
    │   ├── 複数Miniの状態統合監視
    │   ├── 修復指令の配布
    │   └── 全体最適の復旧
    │
    ├── C-2: 復旧ELOスコアリング
    │   ├── 修復成功率の評価
    │   ├── 回復速度の評価
    │   └── Mini別のスコア管理
    │
    └── C-3: System-Wide Self-Healing
        ├── AutoHealMini → Commander診断
        ├── Commander → Mini診断
        └── 双方向メンテナンス
```

## C-1: Commander協調復旧

### 機能

1. **統合監視**
   - 複数Miniの状態を一括監視
   - 異常パターンの検出
   - 影響範囲の分析

2. **修復指令の配布**
   - AutoHealMiniの判断結果を基に、Commanderが修復指令を配布
   - 優先順位の決定
   - 依存関係の考慮

3. **全体最適の復旧**
   - 部分修復ではなく、システム全体の最適化
   - 連鎖的な異常の防止
   - 復旧戦略の最適化

### 実装方針

- `MetaRecoveryCoordinator`クラスを作成
- Commander APIと統合
- Factory Hub経由で各Miniの状態を取得
- AutoHealMiniの判断結果を統合して最適な復旧戦略を決定

## C-2: 復旧ELOスコアリング

### 機能

1. **修復成功率の評価**
   - 各Miniの修復成功率を記録
   - 時間経過による評価の更新

2. **回復速度の評価**
   - 修復にかかる時間を記録
   - 速度スコアの計算

3. **Mini別のスコア管理**
   - ELO式のスコアリング
   - スコアに基づく優先順位付け

### 実装方針

- `RecoveryELOScorer`クラスを作成
- Pattern Registryと統合
- スコアの永続化

## C-3: System-Wide Self-Healing

### 機能

1. **AutoHealMini → Commander診断**
   - AutoHealMiniがCommanderの状態を診断
   - Commanderの異常を検出・修復

2. **Commander → Mini診断**
   - Commanderが各Miniの状態を診断
   - 異常を検出・修復指令を発行

3. **双方向メンテナンス**
   - 相互診断ループ
   - 自己強化型のメンテナンス

### 実装方針

- `BidirectionalHealing`クラスを作成
- Commander APIとAutoHealMiniの双方向通信
- 診断結果の相互フィードバック



