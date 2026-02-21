# 🗺️ ProjectMap Mini

プロジェクト全体のファイル構造をスキャンし、マップを生成・提供するMiniサービス。

## 📁 ファイル構成

```
no_stall_ai/no_stall/mini_services/
  └── project_map_mini.py          # ProjectMap Mini本体

.nostall/
  └── project_map.json              # スキャン結果のキャッシュ（自動生成）

scripts/
  └── run_project_map_mini.ps1     # 起動スクリプト
```

## 🚀 起動方法

### 手動起動

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project
.\scripts\run_project_map_mini.ps1
```

### Orchestrator経由

```powershell
python orchestrator/launchpad.py
```

（`orchestrator/minis_config.json`に既に追加済み）

## 📡 API エンドポイント

### 1. ヘルスチェック

```http
GET /health
```

**レスポンス例：**

```json
{
  "status": "ok",
  "mini": "project_map",
  "root": "C:/Users/kuron/Desktop/gemini_test/compression_project",
  "cache_exists": true
}
```

---

### 2. プロジェクト全体スキャン

```http
POST /scan
Content-Type: application/json

{
  "force": false   // trueならキャッシュ無視してフルスキャン
}
```

**動き：**

- `PROJECT_ROOT` 以下を再帰的にwalk
- ファイル・ディレクトリ情報収集
- `.py` ファイルの簡易 import 解析
- 重複ファイル / オーファン候補 .py を検出
- `.nostall/project_map.json` を更新

**レスポンス例：**

```json
{
  "status": "ok",
  "cached": false,
  "summary": {
    "root": "C:/Users/kuron/...",
    "generated_at": 1731820000.0,
    "files_count": 423,
    "dirs_count": 61,
    "duplicates_by_name": {...},
    "duplicates_by_hash": {...},
    "orphan_py": ["no_stall_ai/no_stall/old/hub_old.py"]
  }
}
```

---

### 3. マップ全体取得

```http
GET /map
```

`project_map.json` の内容全体を返す。

- `files`: 全ファイル情報
- `dirs`: 全ディレクトリ情報
- `imports`: import関係
- `summary`: サマリー情報

---

### 4. ファイル名で検索

```http
POST /find
Content-Type: application/json

{
  "name": "hub_app",   // 部分一致
  "ext": ".py"         // 省略可
}
```

**レスポンス例：**

```json
{
  "status": "ok",
  "count": 2,
  "results": [
    {
      "path": "no_stall_ai/no_stall/hub_app.py",
      "size": 5312,
      "mtime": 1731819000.0,
      "ext": ".py"
    }
  ]
}
```

---

### 5. リファクタ候補のレコメンド

```http
GET /recommendations
```

オーファンファイル、重複ファイルなどの推奨事項を返す。

**レスポンス例：**

```json
{
  "status": "ok",
  "recommendations": [
    {
      "type": "orphan_py",
      "message": "どこからもimportされていない Python ファイルがあります。整理・統合・削除候補かもしれません。",
      "paths": ["no_stall_ai/no_stall/old/hub_old.py", ...]
    },
    {
      "type": "duplicate_names",
      "message": "同名のファイルが複数存在します。バックアップやコピーの整理を検討してください。",
      "items": [["commander.py", ["path1", "path2"]], ...]
    },
    {
      "type": "duplicate_contents",
      "message": "内容が同一と思われるファイルがあります。片側を削除・統合できる可能性があります。",
      "items": [["hash123", ["path1", "path2"]], ...]
    }
  ],
  "summary": {...}
}
```

## 💡 Commander からの使い方

### ファイル検索の例

```python
import requests

def locate_file(name: str, ext: str = ".py") -> Optional[str]:
    """ProjectMap Miniを使ってファイルを検索"""
    resp = requests.post(
        "http://127.0.0.1:8302/find",
        json={"name": name, "ext": ext},
        timeout=3,
    )
    data = resp.json()
    if data.get("count", 0) == 0:
        return None
    return data["results"][0]["path"]  # ベストマッチだけ使う

# 使用例
clarify_path = locate_file("clarify_mini", ".py")
# → "no_stall_ai/no_stall/mini_services/mini_clarify_001.py"
```

### プロジェクトマップ取得の例

```python
import requests

def get_project_map():
    """プロジェクトマップ全体を取得"""
    resp = requests.get("http://127.0.0.1:8302/map", timeout=5)
    return resp.json()

# 使用例
map_data = get_project_map()
print(f"Total files: {map_data['summary']['files_count']}")
print(f"Orphan files: {len(map_data['summary']['orphan_py'])}")
```

## 🔧 設定

### 環境変数

- `PROJECT_ROOT`: プロジェクトルートパス（デフォルト: 自動検出）

### キャッシュ

- キャッシュファイル: `.nostall/project_map.json`
- 初回スキャン時、または `force=true` でフルスキャン
- キャッシュがある場合は `/scan` で `cached: true` が返る

## 📊 検出機能

### 1. 重複ファイル検出

- **同名ファイル**: 同じファイル名が複数存在する場合
- **同一内容ファイル**: SHA1ハッシュが一致するファイル（5MB以下）

### 2. オーファンファイル検出

- どこからもimportされていない`.py`ファイル
- `__init__.py`や`__main__`は除外

### 3. Import関係解析

- 各`.py`ファイルの`import`と`from ... import`を解析
- モジュール間の依存関係を把握

## 🎯 次のステップ

- `Dependency Mini`: importグラフをより詳細に解析
- `Health Mini`連携: 孤立Mini、使われていないMiniを検出
- リアルタイム更新: ファイル変更を監視して自動更新













