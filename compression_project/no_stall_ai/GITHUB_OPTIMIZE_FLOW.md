# GitHub最適化タスク 内部フロー図

**作成日時**: 2025-12-07  
**目的**: 動作確認前の内部フロー確認

---

## 🔄 実行フロー

### 1. スクリプト実行

```
run_github_optimize.py
  ↓
POST /zero_token/loop
  {
    "op": "analyze",
    "intent": "github_optimize_repo_structure",
    "args": {
      "repo_full": "owner/repo",
      "optimize_readme": true,
      "dry_run": true,
      ...
    }
  }
```

### 2. Commander → ZeroTokenRouter

```
ZeroTokenRouter.execute_loop()
  ↓
intent="github_optimize_repo_structure" を検出
  ↓
複雑タスク判定 → ReActPlanner / GFlowNet Explorer を使用
```

### 3. ルーティング

```
op="analyze" → ClarifyMini または AggregatorMini
  ↓
ClarifyMini / AggregatorMini が GitHub API を呼び出し
  ↓
リポジトリ情報取得 → README分析 → 改善案生成
```

### 4. 結果収集

```
各Miniのレスポンスを収集
  ↓
改善案を統合
  ↓
Markdownレポート生成
```

---

## ⚠️ 注意点

### 現在の実装状況

- ✅ `run_github_optimize.py`: 完成
- ✅ `ZeroTokenRouter`: `intent`ベースのルーティング対応済み
- ⚠️ Mini側: `analyze`操作でGitHub最適化を処理する実装が必要

### 期待される動作

1. **ClarifyMini** が `op="analyze"` を受け取る
2. `intent="github_optimize_repo_structure"` を検出
3. GitHub API（GitHubMini経由）でリポジトリ情報を取得
4. README分析・改善案生成
5. 結果を返す

### フォールバック

- Mini側で未実装の場合、エラーレスポンスが返る
- その場合、エラーメッセージを確認してMini側の実装を追加

---

## 🧪 動作確認手順

### ステップ1: Commander起動確認

```powershell
# Commanderが起動しているか確認
curl http://127.0.0.1:8200/commander/health
```

### ステップ2: スクリプト実行

```bash
python run_github_optimize.py --repo owner/no_stall_ai --mode dry --target readme
```

### ステップ3: 結果確認

- エラーが出た場合: エラーメッセージを確認
- 成功した場合: `suggestions/optimization_report_*.md` を確認

---

*動作確認時に必要に応じてMini側の実装を追加します。*




