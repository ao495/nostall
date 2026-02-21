# EnvFix Mini - PATH環境変数診断・修復Mini

PATH環境変数の診断と安全な修復を提供するNoStall Mini

---

## 📋 機能

### ✅ 実装済み（STEP 1 + STEP 2）

#### STEP 1: コア診断機能
- ✅ PATHの取得
- ✅ 形式の解析（旧式/新式）
- ✅ 異常判定（長すぎる・壊れてる・存在しないディレクトリなど）
- ✅ 診断レポート生成（JSON）

#### STEP 2: PATH修復エンジン（安全版）
- ✅ PATHバックアップ作成
- ✅ PATHをリスト形式へ正規化
- ✅ 重複パス検出＆除去
- ✅ 存在しないパスの検出と除去
- ✅ 安全な新PATHの生成
- ✅ 適用案プレビューの生成
- ✅ 実際に書き込む apply_patch() 実装
- ✅ 安全モード / 攻めモードのサポート
- ✅ ドライラン機能

### ⏭️ 今後実装予定

- ⏭️ Commander統合
- ⏭️ ツール検出モジュール
- ⏭️ PATH自動追加テンプレート
- ⏭️ 環境Bootstrap（新規PCセットアップ）

---

## 🚀 使い方

### 基本的な診断

```python
from no_stall.mini_services.envfix_mini import EnvFixMini

mini = EnvFixMini()

# PATH診断実行
diagnosis = mini.diagnose_path()

# サマリー表示
print(f"総パス数: {diagnosis['summary']['total_paths']}")
print(f"問題数: {diagnosis['summary']['total_issues']}")
```

### 診断レポートの生成と保存

```python
# 診断レポートを生成
report = mini.generate_report()

# レポートを保存
saved_path = mini.save_report(report)
print(f"レポート保存: {saved_path}")
```

### タスク処理

```python
# 診断タスク
task = {
    "type": "diagnose",
    "data": {}
}
result = mini.handle_task(task)

# 簡易チェックタスク
task = {
    "type": "check",
    "data": {}
}
result = mini.handle_task(task)

# 修復案生成タスク
task = {
    "type": "plan",
    "data": {
        "mode": "safe"  # "safe" または "aggressive"
    }
}
result = mini.handle_task(task)

# 修復タスク（ドライラン）
task = {
    "type": "fix",
    "data": {
        "mode": "safe",
        "dry_run": True  # 実際には適用しない
    }
}
result = mini.handle_task(task)
```

### PATH修復（STEP2）

```python
# バックアップ作成
backup_path = mini.backup_path()

# 修復案生成（安全モード）
plan = mini.generate_patch_plan(mode="safe")

# 修復案生成（攻めモード）
plan_aggressive = mini.generate_patch_plan(mode="aggressive")

# 修復適用（ドライラン）
result = mini.apply_patch(plan=plan, dry_run=True)

# 修復適用（実際に適用）
# result = mini.apply_patch(plan=plan, dry_run=False)
```

---

## 🧪 テスト実行

### STEP 1 テスト

```bash
python no_stall/mini_services/test_envfix_mini.py
```

### STEP 2 テスト

```bash
python no_stall/mini_services/test_envfix_step2.py
```

これで以下をテストできます:
- バックアップ機能
- 修復案生成（安全モード/攻めモード）
- 修復適用（ドライラン）
- 統合テスト

---

## 📊 診断レポートの構造

```json
{
  "report_type": "path_diagnosis",
  "generated_at": "2025-01-XX...",
  "mini_id": "envfix_mini_001",
  "diagnosis": {
    "timestamp": "...",
    "path_string": "...",
    "path_length": 1234,
    "path_count": 50,
    "format_info": {
      "format": "user_env",
      "is_legacy": false,
      "is_registry_based": false
    },
    "summary": {
      "total_paths": 50,
      "valid_paths": 45,
      "invalid_paths": 2,
      "missing_paths": 3,
      "duplicate_paths": 1,
      "total_issues": 6
    },
    "validated_paths": [...],
    "duplicate_paths": [...],
    "invalid_paths": [...],
    "missing_paths": [...],
    "issues": [...],
    "recommendations": [...]
  }
}
```

---

## 🔍 検出される問題

- **存在しないパス**: ディレクトリが存在しない
- **重複パス**: 同じパスが複数回登録されている
- **無効なパス**: ファイルを指している、相対パスなど
- **長すぎるパス**: WindowsのMAX_PATH（260文字）を超えている
- **旧式フォーマット**: PATHが長すぎる、形式が古い

---

## 📚 次のステップ

1. ✅ STEP 1: コア診断機能（完了）
2. ✅ STEP 2: PATH修復エンジン（安全版）（完了）
3. ⏭️ STEP 3: Commander統合
4. ⏭️ STEP 4: ツール検出モジュール
5. ⏭️ STEP 5: PATH自動追加テンプレート
6. ⏭️ STEP 6: 環境Bootstrap

---

## 🔒 安全機能

- ✅ **自動バックアップ**: 適用前に必ずバックアップを作成
- ✅ **ドライラン**: 実際に適用する前に確認可能
- ✅ **安全モード**: 重複と無効パスのみ除去（推奨）
- ✅ **攻めモード**: ファイルパスも除去（上級者向け）

---

**EnvFix Mini - STEP 1 + STEP 2 完了！** ✅

