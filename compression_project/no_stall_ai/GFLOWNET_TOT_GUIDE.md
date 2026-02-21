# GFlowNet + ToT 実装ガイド（NoStall OS専用版）

## 🎯 概要

NoStall OS専用のGFlowNet + Tree of Thoughts (ToT) 探索エンジンが実装されました。

**特徴**:
- ✅ ZeroToken v2統合（圧縮したまま探索）
- ✅ HSA統合（長期記憶を探索のヒントとして活用）
- ✅ Pattern Registry統合（パターンを報酬として使用）
- ✅ Self-Correct協調（リカバリと探索の統合）
- ✅ ReAct Planner統合（計画生成と探索の統合）

## 🚀 使用方法

### 環境変数で有効化

```powershell
# GFlowNet Explorer を有効化
$env:USE_GFLOWNET="true"

# オプション: ブランチ数と温度を設定
$env:GFLOWNET_BRANCHES="5"  # デフォルト: 3
$env:GFLOWNET_TEMPERATURE="1.2"  # デフォルト: 1.0

# Commanderを起動
python -m uvicorn no_stall.commander:app --reload
```

### プログラムから有効化

```python
from no_stall.commander_zero_token import ZeroTokenRouter

router = ZeroTokenRouter()

# GFlowNet Explorer を有効化
router.enable_gflownet(num_branches=5, sampling_temperature=1.2)

# 無効化
router.disable_gflownet()
```

## 📊 動作の流れ

### 1. 探索開始

複雑タスクが来ると、GFlowNet Explorerが自動的に起動：

1. **ReActPlanner** で複数の計画候補を生成
2. **HSA Memory** から探索ヒントを取得
3. **Pattern Registry** からGood Patternを取得

### 2. 並列探索

各計画候補を並列実行：

1. **ZeroToken v2** で圧縮したまま探索
2. **Self-Correct** と協調してリカバリ
3. 実行結果を記録

### 3. スコアリング

各ブランチをスコアリング：

- 成功率（40%）
- パターン使用率（25%）
- ステップ効率（15%）
- Self-Correctスコア（10%）
- ZeroToken削減率（10%）
- Pattern Registry報酬（10%）

### 4. GFlowNetサンプリング

高スコアのブランチを優先的にサンプリング

### 5. HSA Memoryに記録

最良のブランチの結果をHSA Memoryに記録

## 🎛️ パラメータ調整

### num_branches（ブランチ数）

- **少ない（2-3）**: 高速だが探索範囲が狭い
- **多い（5-10）**: 探索範囲が広いが時間がかかる

### sampling_temperature（サンプリング温度）

- **低い（0.5-0.8）**: 高スコアブランチを優先（保守的）
- **高い（1.5-2.0）**: 多様なブランチを探索（冒険的）

## 📈 期待される効果

### 探索の質の向上

- 複数の計画候補から最適なものを選択
- パターン学習と探索の統合
- 長期記憶を活用した探索

### 通信コストの削減

- ZeroToken v2で圧縮したまま探索
- 不要なブランチを早期にカット

### 成功率の向上

- Self-Correctと協調してリカバリ
- Pattern Registryから最適なパターンを選択

## 🔍 デバッグ

### ログを確認

```
[GFlowNetExplorer] Starting exploration: create_mini (NoStall OS integrated)
[GFlowNetExplorer] Loaded 5 patterns from Pattern Registry
[GFlowNetExplorer] HSA hints loaded for create_mini
[GFlowNetExplorer] Scored 3 branches, best score: 0.852
[GFlowNetExplorer] Sampled 2 branches from 3 candidates
[GFlowNetExplorer] Exploration completed: 2 branches sampled, best score: 0.852
[ZeroTokenRouter] Best branch selected: branch_0_create_mini (score: 0.852, status: success)
```

### 探索統計を確認

`plan_info`に`exploration_stats`が含まれます：

```json
{
  "exploration_stats": {
    "total_branches": 3,
    "best_score": 0.852,
    "pattern_usage_count": 2,
    "self_correct_count": 1,
    "zero_token_savings": 0.78
  }
}
```

## 🎯 次のステップ

1. **経験データの蓄積**: より多くのループを実行して探索の質を向上
2. **パラメータチューニング**: タスクタイプに応じて最適なパラメータを設定
3. **並列実行の最適化**: 実際の並列実行を実装（現在は順次実行）

## 📝 注意事項

- GFlowNet Explorerは複雑タスクでのみ起動します（簡単タスクは通常のルーティングを使用）
- 探索には時間がかかる可能性があります（複数のブランチを実行するため）
- 経験データが少ない初期段階では、探索の効果が限定的な場合があります




