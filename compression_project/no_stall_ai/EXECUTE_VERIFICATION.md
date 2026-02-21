# NoStall OS 自動検証実行手順

## 🚀 実行手順

### ステップ1: Commanderを起動（ターミナル1）

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai
$env:USE_ZERO_TOKEN_V2="true"
python -m uvicorn no_stall.commander:app --reload
```

**確認ポイント**: 
- `[Commander] Zero-Token Router V2 initialized` が表示されること
- `Uvicorn running on http://127.0.0.1:8200` が表示されること

### ステップ2: 自動検証を実行（ターミナル2）

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai
python run_system_check.py
```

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

- **テスト結果サマリー**: 総ループ数、成功率、失敗数、平均実行時間
- **システム統計**: 
  - ループ成功率
  - ZeroToken削減率（全体 & タスクタイプ別 & プロファイル別）
  - Self-Correct成功率
  - ReAct Planner平均ステップ数
  - 総パターン数 / Good Pattern数
  - Top 5 Miniランキング
- **変化**: 成功率の変化、パターン数の増加

## 🎯 次のステップ

レポートの内容を確認後、**GFlowNet + ToT の実装**に進みます。

特に重要な情報：
- ZeroToken削減率（saving_ratio）
- タスクタイプ別の成功率
- Miniランキングの変動




