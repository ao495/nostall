# NoStall OS 経験データ蓄積ガイド

## 🎯 目的

NoStall OSに「経験」を蓄積させ、実際の統計データが入ったレポートを生成する。

## 📋 実行手順

### ステップ1: 検証バッテリーを実行（経験データを蓄積）

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai
python test_wave1_suite.py --repeat 5 --snapshot
```

**実行時間**: 約5-10分（25ループ + スナップショット生成）

**期待される結果**:
- 25個のループが実行される
- ループログが `loop_logs/` に蓄積される
- パターンが `pattern_registry.json` に登録される
- HSAにメモリが蓄積される
- スナップショットが生成される

### ステップ2: 自動検証を再実行（データが入ったレポートを生成）

```powershell
python run_system_check.py
```

**期待される結果**:
- ループ成功率が実際の値になる（0.0% → 実際の値）
- ZeroToken削減率が表示される（平均0.5〜0.9）
- Self-Correct成功率が動く
- ReAct Planner平均ステップ数が変化
- Pattern Registryに数値が入る
- Miniランキングが動く
- HSAのメタ記憶に蓄積される

### ステップ3: レポートを確認

最新のレポートを確認：

```powershell
Get-ChildItem verification_reports\*.md | Sort-Object LastWriteTime -Descending | Select-Object -First 1 | Get-Content
```

または、ファイルを直接開く：

```
verification_reports\verification_report_YYYYMMDD_HHMMSS.md
```

## 📊 レポートに含まれる情報

### テスト結果サマリー
- 総ループ数
- 成功率
- 失敗数
- 平均実行時間

### システム統計
- **ループ成功率**: 実際の成功率（0.0% → 実際の値）
- **ZeroToken削減率**: 平均削減率（0.5〜0.9が期待値）
- **Self-Correct成功率**: リカバリ成功率
- **ReAct Planner平均ステップ数**: 計画の複雑度
- **総パターン数 / Good Pattern数**: 学習したパターン数
- **Top 5 Miniランキング**: 経験値順のMiniランキング

### 変化
- 成功率の変化
- パターン数の増加

## 🎯 次のステップ

レポートの内容を確認後、**GFlowNet + ToT の実装**に進みます。

特に重要な情報：
- **ZeroToken削減率**（saving_ratio）: GFlowNet/ToTの通信層最適化に使用
- **タスクタイプ別の成功率**: 探索戦略の最適化に使用
- **Miniランキングの変動**: 並列実行の優先順位決定に使用

## ⚠️ 注意事項

- Commanderが起動している必要があります
- ZeroToken v2を有効化していると、より詳細な統計が得られます
- Miniが起動していると、より正確な結果が得られます
- 実行には時間がかかります（5-10分）




