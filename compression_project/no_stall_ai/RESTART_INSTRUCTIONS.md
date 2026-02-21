# ClarifyMini & Commander 再起動手順

**作成日時**: 2025-12-07  
**目的**: GitHub最適化ハンドラを反映させる

---

## ✅ 実装完了確認

- ✅ `_handle_github_optimize_repo_structure` 関数追加済み
- ✅ `zero_token_execute` で `op="analyze"` と `intent="github_optimize_repo_structure"` を処理
- ✅ `requests` インポート追加済み

---

## 🔄 再起動手順

### ステップ1: ClarifyMini を再起動

**現在のプロセスを停止**（Ctrl+C）してから：

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai
python -m uvicorn no_stall.minis.clarify_mini.service:app --host 127.0.0.1 --port 8301
```

**確認ポイント**:
- 起動ログにエラーがないこと
- `http://127.0.0.1:8301/health` が応答すること

---

### ステップ2: Commander を再起動

**現在のプロセスを停止**（Ctrl+C）してから：

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai

# 環境変数を設定（推奨）
$env:USE_ZERO_TOKEN_V2="true"
$env:USE_GFLOWNET="true"
$env:GFLOWNET_POLICY="adaptive"

python -m uvicorn no_stall.commander:app --reload
```

**確認ポイント**:
- ログに `Zero-Token Router initialized` が表示されること
- `http://127.0.0.1:8200/commander/health` が応答すること

---

### ステップ3: 実行

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai
python run_github_optimize.py --repo kuron/no_stall_ai --mode dry --target readme
```

---

## 📊 期待される出力

### 成功時

```
[1/4] ZeroToken Loop を実行中...
[DEBUG] History length: 1
[OK] Loop 実行完了 (loop_id: ...)

[2/4] 結果を解析中...
[3/4] レポートを生成中...
[4/4] レポートを保存中...

============================================================
[OK] 最適化完了
============================================================
レポート: suggestions/optimization_report_YYYYMMDD_HHMMSS.md
```

### レポート内容

- **Missing README Sections**: Installation, Usage, Examples など
- **Missing Files**: LICENSE, ISSUE_TEMPLATE, PR_TEMPLATE
- **Improved README Draft**: 改善案のドラフト

---

*再起動後、実行結果を確認してください。*




