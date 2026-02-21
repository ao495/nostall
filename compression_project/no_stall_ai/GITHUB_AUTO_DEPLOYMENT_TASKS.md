# GitHub自動運用タスク - 第三形態実戦投入

**作成日時**: 2025-12-07  
**目的**: 第三形態NoStall OSの初陣として、GitHub自動運用タスクを実装

---

## 🎯 実装タスク一覧

### タスクA: 新規リポジトリ自動作成（構成・READMEつき）

#### 概要
- リポジトリ名、説明、初期ファイル生成まで自動化
- Pattern Registryで「良いリポ構成」を学習
- GFlowNet探索で最適な構成を選択

#### 実装内容

**タスクタイプ**: `github_create_repo_with_structure`

**リクエスト例**:
```json
{
  "task_type": "github_create_repo_with_structure",
  "target": "new-repo-name",
  "metadata": {
    "repo_name": "new-repo-name",
    "description": "Repository description",
    "is_private": false,
    "template_type": "python_project",  // python_project, nodejs_project, go_project, etc.
    "include_readme": true,
    "include_license": true,
    "include_github_actions": true,
    "include_docker": false
  }
}
```

**実行フロー**:
1. **ClarifyMini**: リポジトリ要件を明確化
2. **ReActPlanner**: リポジトリ構成プランを生成（複数候補）
3. **GFlowNet Explorer**: 最適な構成プランを探索・選択
4. **GitHubMini**: リポジトリ作成
5. **GenerateMini**: README.md生成
6. **GenerateMini**: LICENSE生成（選択時）
7. **GenerateMini**: .github/workflows/*.yml生成（選択時）
8. **GitHubMini**: 初期ファイルをコミット・プッシュ
9. **Pattern Registry**: 成功パターンを記録

**期待される効果**:
- パターン成長速度: 1.6倍/週 → **2.0倍/週**
- 探索成功率: 82% → **88%**
- ZeroToken削減率: 81% → **85%**

---

### タスクB: Issue → PR 自動生成フロー

#### 概要
- Issueの内容からPRを自動生成
- 要点抽出、差分生成、PR文書、コミットメッセージテンプレ生成
- GFlowNet探索で最適なPR戦略を選択

#### 実装内容

**タスクタイプ**: `github_issue_to_pr`

**リクエスト例**:
```json
{
  "task_type": "github_issue_to_pr",
  "target": "issue_123",
  "metadata": {
    "repo_full": "owner/repo",
    "issue_number": 123,
    "branch_name": "feature/issue-123",
    "base_branch": "main",
    "auto_commit": true,
    "auto_push": true
  }
}
```

**実行フロー**:
1. **ClarifyMini**: Issue内容を分析・要点抽出
2. **ReActPlanner**: PR生成プランを生成（複数候補）
3. **GFlowNet Explorer**: 最適なPR戦略を探索・選択
4. **GitHubMini**: ブランチ作成
5. **GenerateMini**: 変更内容のコード生成（必要に応じて）
6. **GenerateMini**: PRタイトル・本文生成
7. **GenerateMini**: コミットメッセージテンプレ生成
8. **GitHubMini**: コミット・プッシュ（auto_commit=true時）
9. **GitHubMini**: PR作成
10. **Pattern Registry**: 成功パターンを記録

**期待される効果**:
- パターン成長速度: 2.0倍/週 → **2.2倍/週**
- 探索成功率: 88% → **90%**
- Mini選択精度: 80% → **82%**

---

### タスクC: 既存リポジトリのREADME/構造最適化

#### 概要
- 既存リポジトリのREADME、構造を分析・最適化
- Pattern Registryで「良いリポ構成」を参照
- GFlowNet探索で最適な改善案を選択

#### 実装内容

**タスクタイプ**: `github_optimize_repo_structure`

**リクエスト例**:
```json
{
  "task_type": "github_optimize_repo_structure",
  "target": "owner/repo",
  "metadata": {
    "repo_full": "owner/repo",
    "optimize_readme": true,
    "optimize_structure": true,
    "add_missing_files": true,  // LICENSE, CONTRIBUTING.md, etc.
    "improve_documentation": true
  }
}
```

**実行フロー**:
1. **ClarifyMini**: リポジトリ構造を分析
2. **ReActPlanner**: 最適化プランを生成（複数候補）
3. **GFlowNet Explorer**: 最適な改善案を探索・選択
4. **Pattern Registry**: Good Patternから「良いリポ構成」を参照
5. **GenerateMini**: README改善案生成
6. **GenerateMini**: 不足ファイル生成（LICENSE, CONTRIBUTING.md等）
7. **CheckMini**: 構造の整合性チェック
8. **GitHubMini**: 改善案をコミット・プッシュ
9. **Pattern Registry**: 成功パターンを記録

**期待される効果**:
- パターン成長速度: 2.2倍/週 → **2.5倍/週**（Pattern Registryへの蓄積が爆速）
- 探索成功率: 90% → **92%**
- ZeroToken削減率: 85% → **88%**

---

## 🚀 実装優先度

### 推奨順序: **C → A → B**

**理由**:
1. **C（既存リポ最適化）**: Pattern Registryへの蓄積が爆速で効く
2. **A（新規リポ作成）**: Cで蓄積したパターンを活用
3. **B（Issue→PR）**: A・Cで蓄積したパターンと経験値を活用

---

## 📋 実装チェックリスト

### 共通実装項目

- [ ] ZeroToken v2統合（通信コスト削減）
- [ ] GFlowNet Explorer統合（探索最適化）
- [ ] Pattern Registry統合（パターン学習）
- [ ] HSA Memory統合（長期記憶）
- [ ] Self-Correct統合（エラーリカバリ）
- [ ] ReAct Planner統合（計画生成）

### タスクA: 新規リポジトリ自動作成

- [ ] `github_create_repo_with_structure`タスクタイプの実装
- [ ] リポジトリテンプレートの定義（python_project, nodejs_project等）
- [ ] README生成ロジック
- [ ] LICENSE生成ロジック
- [ ] GitHub Actions生成ロジック
- [ ] 初期ファイル生成・コミット・プッシュ

### タスクB: Issue → PR 自動生成

- [ ] `github_issue_to_pr`タスクタイプの実装
- [ ] Issue内容分析・要点抽出
- [ ] PRタイトル・本文生成
- [ ] コミットメッセージテンプレ生成
- [ ] ブランチ作成・コミット・プッシュ・PR作成

### タスクC: 既存リポ最適化

- [ ] `github_optimize_repo_structure`タスクタイプの実装
- [ ] リポジトリ構造分析
- [ ] Pattern Registryからの「良いリポ構成」参照
- [ ] README改善案生成
- [ ] 不足ファイル生成（LICENSE, CONTRIBUTING.md等）
- [ ] 構造整合性チェック

---

## 🧪 テストケース

### タスクA: 新規リポジトリ自動作成

```python
test_cases = [
    {
        "name": "Pythonプロジェクトの新規リポ作成",
        "request": {
            "task_type": "github_create_repo_with_structure",
            "target": "test-python-repo",
            "metadata": {
                "repo_name": "test-python-repo",
                "description": "Test Python project",
                "template_type": "python_project",
                "include_readme": True,
                "include_license": True,
                "include_github_actions": True
            }
        }
    },
    {
        "name": "Node.jsプロジェクトの新規リポ作成",
        "request": {
            "task_type": "github_create_repo_with_structure",
            "target": "test-nodejs-repo",
            "metadata": {
                "repo_name": "test-nodejs-repo",
                "description": "Test Node.js project",
                "template_type": "nodejs_project",
                "include_readme": True,
                "include_license": True
            }
        }
    }
]
```

### タスクB: Issue → PR 自動生成

```python
test_cases = [
    {
        "name": "IssueからPR生成",
        "request": {
            "task_type": "github_issue_to_pr",
            "target": "issue_123",
            "metadata": {
                "repo_full": "owner/repo",
                "issue_number": 123,
                "branch_name": "feature/issue-123",
                "base_branch": "main",
                "auto_commit": True,
                "auto_push": True
            }
        }
    }
]
```

### タスクC: 既存リポ最適化

```python
test_cases = [
    {
        "name": "既存リポのREADME最適化",
        "request": {
            "task_type": "github_optimize_repo_structure",
            "target": "owner/repo",
            "metadata": {
                "repo_full": "owner/repo",
                "optimize_readme": True,
                "add_missing_files": True
            }
        }
    }
]
```

---

## 📊 期待される成長曲線

### 1週間後

- **パターン成長速度**: 1.6倍/週 → **2.0倍/週**
- **探索成功率**: 82% → **88%**
- **ZeroToken削減率**: 81% → **85%**
- **Mini選択精度**: 72% → **80%**

### 2週間後

- **パターン成長速度**: 2.0倍/週 → **2.5倍/週**
- **探索成功率**: 88% → **92%**
- **ZeroToken削減率**: 85% → **88%**
- **Mini選択精度**: 80% → **85%**

### 1ヶ月後

- **パターン成長速度**: 2.5倍/週 → **3.0倍/週**
- **探索成功率**: 92% → **95%**
- **ZeroToken削減率**: 88% → **93%**
- **Mini選択精度**: 85% → **90%**

---

## 🎯 次のステップ

1. **タスクタイプの実装**: Commanderに新しいタスクタイプを追加
2. **GFlowNet探索の統合**: 各タスクでGFlowNet Explorerを活用
3. **Pattern Registry統合**: 成功パターンを自動記録
4. **テスト実行**: 各タスクを実行して動作確認
5. **ダッシュボード確認**: 成長曲線を確認

---

*このプランに基づいて実装を開始すると、第三形態の実測値が理論値に近づいていきます。*




