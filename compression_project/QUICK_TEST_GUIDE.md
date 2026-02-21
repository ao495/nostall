# 🧪 NoStall Ecosystem Phase 2 クイックテストガイド

## 📋 テスト前の準備

### 1. 必要なサービスを起動

以下のいずれかの方法でサービスを起動してください：

#### 方法A: Orchestratorで一括起動（推奨）

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project
python orchestrator/launchpad.py
```

#### 方法B: 個別起動

```powershell
# 1. Commander（必須）
.\scripts\run_commander.ps1

# 2. ProjectMap Mini（必須）
.\scripts\run_project_map_mini.ps1

# 3. Ecosystem Report Mini（テスト対象）
.\scripts\run_ecosystem_report_mini.ps1

# 4. Dependency Graph Mini（オプション）
.\scripts\run_dependency_graph_mini.ps1

# 5. Auto Clean Mini（オプション）
.\scripts\run_auto_clean_mini.ps1
```

---

## ✅ テスト1: Commander自動ファイル検索

### PowerShellコマンド

```powershell
irm "http://127.0.0.1:8200/commander/run" `
  -Method POST `
  -ContentType "application/json" `
  -Body '{ "text": "clarify mini のコードを少し修正したい", "operation": "edit" }'
```

### 期待される結果

- `status: "ok"`
- ログに `[Commander] Auto-located target file:` が表示される
- エラーなし

### Pythonテスト

```python
import requests
import json

r = requests.post(
    "http://127.0.0.1:8200/commander/run",
    json={
        "text": "clarify mini のコードを少し修正したい",
        "operation": "edit"
    },
    timeout=30
)

print(json.dumps(r.json(), indent=2, ensure_ascii=False))
```

---

## ✅ テスト2: 生態系レポートMini

### PowerShellコマンド

```powershell
irm "http://127.0.0.1:8303/report"
```

### 期待される結果

- `status: "ok"`
- `health_score` が0-100の範囲で返る
- `report_markdown` にMarkdown形式のレポートが含まれる
- レスポンス時間 < 100ms

### Pythonテスト

```python
import requests
import json

r = requests.get("http://127.0.0.1:8303/report", timeout=10)
data = r.json()

print("Health Score:", data['summary']['health_score'])
print("\nReport Preview:")
print(data['report_markdown'][:500])
```

---

## 🔍 テスト3: 依存グラフMini（オプション）

### PowerShellコマンド

```powershell
irm "http://127.0.0.1:8304/graph"
```

### 期待される結果

- `status: "ok"`
- `dot` フィールドにGraphViz DOT形式のグラフが含まれる
- `stats` に統計情報が含まれる

---

## 🧹 テスト4: 自動整理Mini（Dry Run）（オプション）

### PowerShellコマンド

```powershell
irm "http://127.0.0.1:8305/clean?dry_run=true" -Method POST
```

### 期待される結果

- `status: "ok"`
- `dry_run: true`
- `duplicates_moved`, `orphans_moved`, `backups_moved` に移動予定ファイル数が表示される
- 実際のファイル移動は行われない

---

## 🚀 一括テスト実行

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project
python test_ecosystem_phase2.py
```

---

## 📊 テスト結果の確認ポイント

### Commander自動ファイル検索
- ✅ ファイルが自動で見つかる
- ✅ ログに `Auto-located` が表示される
- ✅ エラーなし

### 生態系レポート
- ✅ 健康スコアが計算される
- ✅ Markdownレポートが生成される
- ✅ レスポンスが高速（<100ms）

### 依存グラフ
- ✅ DOT形式のグラフが生成される
- ✅ 統計情報が正確

### 自動整理
- ✅ Dry runで安全に確認できる
- ✅ 移動予定ファイルが正しく検出される

---

## 🐛 トラブルシューティング

### サービスが起動しない

1. ポートが使用中か確認：
   ```powershell
   netstat -ano | findstr "8200 8302 8303 8304 8305"
   ```

2. ポートを解放：
   ```powershell
   python orchestrator/launchpad.py --stop
   ```

3. 個別に起動してエラーログを確認

### ProjectMap Miniのキャッシュがない

```powershell
irm "http://127.0.0.1:8302/scan" -Method POST -Body '{"force": true}' -ContentType "application/json"
```

---

## 📝 次のステップ

テストが成功したら：

1. **生態系レポートを確認**して、プロジェクトの健康状態を把握
2. **依存グラフを可視化**して、モジュール間の関係を理解
3. **自動整理（dry_run）で確認**して、整理候補を把握
4. **Commander自動検索**を使って、実際の開発タスクを試す













