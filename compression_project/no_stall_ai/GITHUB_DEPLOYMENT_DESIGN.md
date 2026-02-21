# GitHub自動運用 - 実装設計書（D: 全部まとめて C→A→B）

**作成日時**: 2025-12-07  
**目的**: 第三形態NoStall OSのGitHub自動運用タスクの実装設計を確定

---

## 🎯 実装方針の確定

### 1. ターゲットリポジトリ（C: 既存リポ最適化）

#### 推奨: **`no_stall_ai` 本体**

**理由**:
- 今後も長くメンテするメイン作品
- 第三形態の実装が完了しているため、最適化の効果が明確に見える
- README、ディレクトリ構造、ドキュメントの改善が即座に価値になる
- Pattern Registryへの蓄積が爆速で効く（自分自身を最適化する = 学習データが完璧）

#### 代替候補（必要に応じて）
- Excel圧縮ツールのリポジトリ（もし存在する場合）
- その他の公開予定作品

**決定**: `no_stall_ai` 本体を最初のターゲットとする

---

### 2. 最初の運用方針

#### 推奨: **DRY RUN（提案のみ）モード**

**理由**:
- 安全性: 勝手にpush/mergeされるリスクを排除
- 学習効果: 提案を見て「NoStallがどう判断したか」を確認できる
- 段階的導入: 信頼が積み重なってから自動pushを解禁

#### DRY RUNモードの動作

**C: 既存リポ最適化**:
- README改善案をMarkdownで生成（`suggestions/readme_improvements.md`）
- ディレクトリ構造診断レポートを生成（`suggestions/structure_diagnosis.md`）
- 改善パッチ案をdiff形式で生成（`suggestions/patches/`）
- **実際のpush/mergeは行わない**

**A: 新規リポ自動作成**:
- リポジトリ作成は実行（GitHub APIで作成）
- ローカルにファイル生成（`output/repo-name/`）
- README、LICENSE、.github/workflows等を生成
- **pushは提案のみ（`--dry-run`時はpushしない）**

**B: Issue → PR 自動生成**:
- PRをDraftモードで作成（`draft: true`）
- または、PR案をMarkdownで生成（`suggestions/pr_draft.md`）
- **実際のmergeは行わない**

#### 段階的導入プラン

**Week 1-2: 完全DRY RUN**
- すべての変更は提案のみ
- 人間がレビューしてから手動適用

**Week 3-4: 一部自動push解禁**
- 自動フォーマット、バッジ追加など可逆な変更のみ自動push
- 重要変更（README大幅改変、CI変更）は提案モードのまま

**Week 5以降: 実運用モード**
- 信頼が積み重なったタスクのみ自動push
- 重要変更は引き続き提案モード

**決定**: 最初は完全DRY RUNモードで開始

---

### 3. 優先したいアウトプット

#### 推奨: **README改善を最優先**

**理由**:
- 即座に価値が見える（リポジトリの第一印象が改善）
- Pattern Registryへの蓄積が爆速（良いREADMEパターンがすぐに学習される）
- 他のタスク（A: 新規リポ作成、B: Issue→PR）でも再利用できる
- ディレクトリ構造やIssue/PRテンプレは、README改善の後に自然に整備される

#### 優先順位

1. **README改善**（最優先）
   - 現在のREADMEを分析
   - 不足しているセクションを特定
   - 改善案を生成（Markdown形式）
   - 例: インストール手順、使い方、Examples、Contributing、LICENSE情報など

2. **ディレクトリ構造の整理**（2番目）
   - 現在の構造を分析
   - わかりにくい/散らかっている箇所を指摘
   - 改善案を生成（構造図 + 説明）

3. **Issue/PRテンプレ整備**（3番目）
   - .github/ISSUE_TEMPLATE/ の作成
   - .github/PULL_REQUEST_TEMPLATE.md の作成
   - 改善案を生成

**決定**: README改善を最優先、その後ディレクトリ構造、最後にIssue/PRテンプレ

---

## 📋 実装設計詳細

### C: 既存リポ最適化（最優先）

#### タスクタイプ: `github_optimize_repo_structure`

#### リクエスト例

```json
{
  "task_type": "github_optimize_repo_structure",
  "target": "owner/no_stall_ai",
  "metadata": {
    "repo_full": "owner/no_stall_ai",
    "optimize_readme": true,
    "optimize_structure": true,
    "add_missing_files": true,
    "improve_documentation": true,
    "dry_run": true,
    "output_dir": "suggestions"
  }
}
```

#### 実行フロー（DRY RUNモード）

1. **ClarifyMini**: リポジトリ構造を分析
   - GitHub APIでリポジトリ情報を取得
   - README.mdを取得・分析
   - ディレクトリ構造を取得・分析
   - 既存のファイル（LICENSE, CONTRIBUTING.md等）を確認

2. **ReActPlanner**: 最適化プランを生成（複数候補）
   - README改善プラン候補（3-5案）
   - ディレクトリ構造改善プラン候補（2-3案）
   - 不足ファイル追加プラン候補（1-2案）

3. **GFlowNet Explorer**: 最適な改善案を探索・選択
   - Pattern Registryから「良いリポ構成」を参照
   - HSA Memoryから過去の成功パターンを参照
   - 各プラン候補をスコアリング
   - 最適なプランを選択

4. **GenerateMini**: 改善案を生成
   - README改善案（`suggestions/readme_improvements.md`）
   - ディレクトリ構造診断レポート（`suggestions/structure_diagnosis.md`）
   - 不足ファイル案（`suggestions/missing_files/`）
   - 改善パッチ案（`suggestions/patches/`）

5. **CheckMini**: 構造の整合性チェック
   - 生成された改善案の整合性をチェック
   - エラーがあれば修正提案

6. **Pattern Registry**: 成功パターンを記録
   - 改善案生成の成功パターンを記録
   - Good Patternとして登録（成功した場合）

#### 出力ファイル構造

```
suggestions/
├── readme_improvements.md          # README改善案
├── structure_diagnosis.md            # ディレクトリ構造診断レポート
├── missing_files/                   # 不足ファイル案
│   ├── LICENSE
│   ├── CONTRIBUTING.md
│   └── .github/
│       ├── ISSUE_TEMPLATE/
│       └── PULL_REQUEST_TEMPLATE.md
└── patches/                         # 改善パッチ案
    ├── readme.patch
    └── structure.patch
```

---

### A: 新規リポ自動作成（2番目）

#### タスクタイプ: `github_create_repo_with_structure`

#### リクエスト例

```json
{
  "task_type": "github_create_repo_with_structure",
  "target": "new-repo-name",
  "metadata": {
    "repo_name": "new-repo-name",
    "description": "Repository description",
    "is_private": false,
    "template_type": "python_project",
    "include_readme": true,
    "include_license": true,
    "include_github_actions": true,
    "dry_run": false,  // リポ作成は実行、pushはdry_runで制御
    "output_dir": "output"
  }
}
```

#### 実行フロー

1. **ClarifyMini**: リポジトリ要件を明確化
2. **ReActPlanner**: リポジトリ構成プランを生成（複数候補）
3. **GFlowNet Explorer**: 最適な構成プランを探索・選択
   - Pattern Registryから「良いリポ構成」を参照（Cで蓄積したパターン）
4. **GitHubMini**: リポジトリ作成（実行）
5. **GenerateMini**: README.md生成
6. **GenerateMini**: LICENSE生成
7. **GenerateMini**: .github/workflows/*.yml生成
8. **GitHubMini**: 初期ファイルをコミット・プッシュ（dry_run=false時のみ）

---

### B: Issue → PR 自動生成（3番目）

#### タスクタイプ: `github_issue_to_pr`

#### リクエスト例

```json
{
  "task_type": "github_issue_to_pr",
  "target": "issue_123",
  "metadata": {
    "repo_full": "owner/repo",
    "issue_number": 123,
    "branch_name": "feature/issue-123",
    "base_branch": "main",
    "draft": true,  // Draft PRとして作成
    "dry_run": false  // PR作成は実行、mergeは行わない
  }
}
```

#### 実行フロー

1. **ClarifyMini**: Issue内容を分析・要点抽出
2. **ReActPlanner**: PR生成プランを生成（複数候補）
3. **GFlowNet Explorer**: 最適なPR戦略を探索・選択
   - Pattern Registryから「良いPRパターン」を参照
4. **GitHubMini**: ブランチ作成
5. **GenerateMini**: 変更内容のコード生成（必要に応じて）
6. **GenerateMini**: PRタイトル・本文生成
7. **GenerateMini**: コミットメッセージテンプレ生成
8. **GitHubMini**: コミット・プッシュ（dry_run=false時のみ）
9. **GitHubMini**: PR作成（draft=true時はDraft PR）

---

## 🛠️ 実装準備

### 必要なファイル

1. **`run_github_optimize.py`** - Cタスク実行スクリプト
2. **`run_github_bootstrap.py`** - Aタスク実行スクリプト
3. **`run_issue_to_pr.py`** - Bタスク実行スクリプト
4. **`commander.py`** - 新しいタスクタイプのハンドラー追加

### 環境変数

```bash
# DRY RUNモード（デフォルト: true）
GITHUB_DRY_RUN=true

# 出力ディレクトリ
GITHUB_SUGGESTIONS_DIR=suggestions
GITHUB_OUTPUT_DIR=output

# GitHub API設定
GITHUB_TOKEN=your_token_here
```

---

## 📊 期待される効果

### C: 既存リポ最適化（最優先）

**1週間後**:
- README改善案が生成される
- Pattern Registryに「良いREADMEパターン」が蓄積
- パターン成長速度: 1.6倍/週 → **2.0倍/週**

**2週間後**:
- ディレクトリ構造改善案が生成される
- Issue/PRテンプレが整備される
- パターン成長速度: 2.0倍/週 → **2.5倍/週**

### A: 新規リポ自動作成

**Cで蓄積したパターンを活用**:
- 新規リポ作成時に、Cで学習した「良いリポ構成」を自動適用
- 探索成功率: 88% → **90%**

### B: Issue → PR 自動生成

**A・Cで蓄積したパターンと経験値を活用**:
- PR生成時に、過去の成功パターンを参照
- Mini選択精度: 80% → **85%**

---

## 🎯 次のステップ

1. **設計確認**: この設計で問題ないか確認
2. **実装開始**: Cタスク（既存リポ最適化）から実装開始
3. **動作確認**: DRY RUNモードで動作確認
4. **段階的導入**: 信頼が積み重なってから自動pushを解禁

---

*この設計に基づいて実装を開始すると、第三形態の実測値が理論値に近づいていきます。*




