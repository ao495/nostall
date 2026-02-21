# NoStall OS 自動検証 - クイックスタート

## 📍 ファイルの場所

`run_system_check.py` は以下の場所にあります：

```
C:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai\run_system_check.py
```

## 🚀 実行方法

### ステップ1: 正しいディレクトリに移動

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai
```

### ステップ2: Commanderを起動（別のターミナルで）

```powershell
# ZeroToken v2を有効化（推奨）
$env:USE_ZERO_TOKEN_V2="true"
python -m uvicorn no_stall.commander:app --reload
```

### ステップ3: 自動検証を実行

```powershell
python run_system_check.py
```

## 📊 レポートの確認

レポートは以下の場所に保存されます：

```
verification_reports\verification_report_YYYYMMDD_HHMMSS.md
```

最新のレポートを確認：

```powershell
Get-ChildItem verification_reports\*.md | Sort-Object LastWriteTime -Descending | Select-Object -First 1
```

## 🎯 ダッシュボードから実行（GUI）

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai
streamlit run loop_dashboard.py
```

→ サイドバーの「🚀 自動検証開始」ボタンをクリック

## ⚠️ 注意事項

- Commanderが起動している必要があります
- Miniが起動しているとより正確な結果が得られます
- ZeroToken v2を有効化すると、通信コスト削減率も計測されます

## 📝 レポート内容

生成されるレポートには以下が含まれます：

- テスト結果サマリー（総ループ数、成功率、失敗数、平均実行時間）
- システム統計（ループ成功率、ZeroToken削減率、Self-Correct成功率、ReAct Planner統計、Pattern統計、Miniランキング）
- 変化（成功率の変化、パターン数の増加）




