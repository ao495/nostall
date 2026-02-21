# NoStall PDCA Architecture

## 概要

NoStallの実行・評価・改善を明確に分割する「AI版PDCA」をOSレイヤーに実装した構造。

## 3レイヤー構造

### Phase 1: Execution（実行）
- **ファイル**: `pdca_architecture.py` - `ExecutionEngine`
- **役割**: CommanderがMiniを選ぶだけに専念
- **特徴**:
  - 過去の評価結果は参照しない
  - 高速・軽量・止まらないことが最優先
  - 選択ロジック以外はやらない

### Phase 2: Evaluation（評価）
- **ファイル**: `pdca_architecture.py` - `EvaluationEngine`
- **役割**: 実行結果を評価する
- **特徴**:
  - 残差解析
  - BADPattern検出
  - 異常検出
  - **研究者型の判定**（逆再生ログを参照）

### Phase 3: Improvement（改善）
- **ファイル**: `pdca_architecture.py` - `ImprovementAgent`
- **役割**: 評価結果を基にCommanderを改善する
- **特徴**:
  - ELO更新
  - ペナルティ反映
  - Personality補正
  - 経験ログ学習

## データフロー

```
Commander選択
    ↓
[Execution] 実行ログ記録
    ↓
[Evaluation] 評価（非同期）
    ↓
[Improvement] 改善アクション実行
    ↓
次回の実行に反映
```

## メリット

1. **バグの発生箇所を自動で切り分けられる**
   - 実行のバグなのか
   - 評価の誤判定なのか
   - 改善の適用ミスなのか

2. **Personality Voting が劇的に安定**
   - 研究者型Cが「実行」に割り込む必要がなくなる
   - 純粋に"評価レイヤー専属AI"として動ける

3. **Commander がスケール可能になる**
   - Execution ↔ Evaluation ↔ Improvement が別プロセス
   - Miniを100個に増やしても破綻しない

4. **NoStall が本当の OS レイヤーになる**
   - PDCAを「OSとしての仕組み」に落とし込める
   - 単なるAIルーターじゃなくて **AI運用OS** に完全進化

## 実装状況

- ✅ Phase 1: Execution - 実装完了
- ✅ Phase 2: Evaluation - 実装完了（研究者型の判定含む）
- ✅ Phase 3: Improvement - 実装完了
- ✅ PDCA統合 - 実装完了

## 次のステップ

1. Commanderとの統合（`commander.py`にPDCAを組み込む）
2. 研究者CommanderをEvaluation専属に変更
3. 非同期評価の最適化



