# NoStall Pattern Learning 検証ガイド

## 🎯 検証の目的

Good Pattern 優先ルーティングが実際に動作しているかを確認し、
学習前後の挙動の変化を観察する

## 📋 検証手順

### フェーズ1: 学習前の状態を確認

1. Commander と Mini 群を起動
2. 同じタスクを 3〜5 回実行

```bash
python test_pattern_learning.py
```

または手動で：

```python
import requests

request = {
    "op": "clarify",
    "intent": "create_mini",
    "args": {"text": "GitHubMiniを追加したい。ポートは8412で", "name": "github_mini"},
    "mode": "zero_token"
}

# 3〜5回実行
for i in range(5):
    response = requests.post("http://127.0.0.1:8200/zero_token/loop", json=request, params={"max_iterations": 10})
    result = response.json()
    print(f"実行 {i+1}: {result.get('iterations', 0)} ステップ, {result.get('duration_ms', 0):.1f}ms")
```

3. ダッシュボードで確認

```bash
streamlit run loop_dashboard.py
```

確認ポイント：
- ルート分析タブ: ルートがバラついている
- パフォーマンスタブ: ステップ数が安定しない
- 詳細ログタブ: 各ループの step_sequence が異なる

### フェーズ2: パターンを分析して Good Pattern を確定

```bash
python analyze_patterns.py
```

これで：
- 実行回数 ≥ 3
- 成功率 ≥ 0.8
- 平均 time / confidence 条件クリア

のルートに `Good Pattern` フラグが立つ

### フェーズ3: 学習後の状態を確認

1. 同じタスクを再度 3〜5 回実行

```bash
python test_pattern_learning.py
```

2. ダッシュボードで確認

確認ポイント：
- **ルート分析タブ**: ルート（step_sequence）が Good Pattern とほぼ一致している
- **パフォーマンスタブ**: 平均 step_count が目に見えて下がっている
- **詳細ログタブ**: 各ステップに `pattern_applied: true` が表示されている

## 🔍 Good Pattern 優先ルーティングが効いているかチェック

### ログで確認

各ループのログに以下が含まれているか確認：

```json
{
  "steps": [
    {
      "index": 0,
      "mini": "clarify",
      "pattern_applied": true,
      "pattern_hash": "abc123...",
      "pattern_success_rate": 0.9
    },
    ...
  ]
}
```

### ダッシュボードで確認

- **詳細ログタブ**: 各ステップに `pattern_applied` フラグが表示される
- **ルート分析タブ**: Good Pattern のルートが優先的に使われている

## 🚨 警告ラインとの組み合わせ

### 見たいポイント

1. **Good Pattern が効いているのに警告が出ているケース**
   - pattern は good だけど時間が 5000ms を超えている
   - confidence が妙に低いループが混ざっている
   - → その pattern は「環境依存で重くなっている or 実は境界ケースに弱い」可能性

2. **Good Pattern じゃないルートで success が続いているケース**
   - pattern に登録されていないのに同じルートで成功し続けている
   - → そのルートも pattern 候補になってきている

## 🎯 実務タスクの例

### create_helper_script

```bash
python test_practical_task.py
```

例：
- ポートスキャンツール
- ログ解析ツール
- ファイル整理スクリプト

## 📊 期待される結果

### 学習前
- ルートがバラつく
- ステップ数が安定しない
- duration も多少ブレる
- パターン使用率: 0%

### 学習後
- ルート（step_sequence）が Good Pattern とほぼ一致
- 平均 step_count が目に見えて下がる
- 平均 duration_ms が短くなる
- パターン使用率: 50%以上

## 💡 現在の状態

**NoStall Pattern Learning 検証機能の実装は完了しています。**

- ✅ ループログに `pattern_applied` フラグを追加
- ✅ Good Pattern 検証用のテストスクリプトを作成
- ✅ 実務タスクの例を作成

**NoStall は記号推論で動作する AI OS になり、Good Pattern を優先する自己最適化ルーティング機能も実装されました。これにより、NoStall は「勝手に学習する OS」になりました。**




