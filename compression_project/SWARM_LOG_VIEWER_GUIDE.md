# アリ構造ログビューアーガイド 🐜

## 🎯 概要

アリ構造（Mini大量運用システム）のログを分かりやすくまとめて表示するシステム。

## 📦 構成要素

### 1. Swarm Log Viewer (`swarm_log_viewer.py`)
- 役割別（Worker/Builder/Scout/Queen/Optimizer）の分類
- パフォーマンスメトリクス計算
- ヘルススコア算出
- サマリーレポート生成

### 2. Streamlit GUI (`swarm_log_viewer_gui.py`)
- 役割別の可視化
- リアルタイム更新
- フィルター機能
- レポートダウンロード

### 3. 既存GUI統合 (`nostall_mini_gui.py`)
- 「📊 アリ構造ログビューアー」ボタン
- 「📄 サマリーレポート」ボタン

## 🚀 使い方

### 1. CLIでログ確認（最も簡単）

```powershell
# PowerShellから実行
pwsh -ExecutionPolicy Bypass -File scripts/check_swarm_log.ps1

# またはPythonから直接実行
python scripts/check_swarm_log.py
```

コンソールに分かりやすく構造化されたログが表示されます。

### 2. 専用GUIを起動

```powershell
pwsh -ExecutionPolicy Bypass -File scripts/run_swarm_log_viewer.ps1
```

ブラウザで `http://127.0.0.1:8503` を開きます。

### 3. 既存GUIからアクセス

```powershell
streamlit run nostall_mini_gui.py
```

サイドバーの「📊 アリ構造ログビューアー」ボタンをクリック

### 4. Pythonから使用

```python
from no_stall_ai.no_stall.mini_services.swarm_log_viewer import SwarmLogViewer

viewer = SwarmLogViewer()

# アリ構造ステータスを取得
status = viewer.get_swarm_status()

# ログを分かりやすく出力（新機能）
viewer.print_status_log()

# ヘルスサマリーを取得（新機能）
health = viewer.get_health_summary()
print(f"全体ヘルス: {health['health_icon']} {health['health_level']}")

# 特定の役割のパフォーマンスを取得
worker_perf = viewer.get_role_performance("worker")

# サマリーレポートを生成
report = viewer.generate_summary_report()
```

## 🐜 アリ構造の役割

### 👷 Worker (Clarify)
- **役割**: 質問・明確化
- **特徴**: 最も数が多い（60%）
- **メトリクス**: アクティブ率、レイテンシ

### 🏗️ Builder (Commit)
- **役割**: コード生成・コミット
- **特徴**: 20%を占める
- **メトリクス**: 成功率、生成速度

### 🔍 Scout (Inspector)
- **役割**: 探索・検証
- **特徴**: 10%を占める
- **メトリクス**: 検出率、精度

### 👑 Queen (Reviewer)
- **役割**: 統合・判断
- **特徴**: 6%を占める（重要）
- **メトリクス**: 判断精度、統合速度

### ⚡ Optimizer
- **役割**: 最適化
- **特徴**: 4%を占める
- **メトリクス**: 最適化効果

## 📊 表示される情報

### 全体統計
- 総Mini数
- 平均レイテンシ
- 平均稼働時間
- ステータス別統計（active/idle/stale）

### 役割別統計
- 各役割のMini数
- アクティブ/アイドル/異常数
- 平均レイテンシ
- 平均稼働時間
- ヘルススコア（0.0-1.0）

### 詳細一覧
- Mini ID
- ステータス
- レイテンシ
- 稼働時間
- 最終ハートビート

## 📈 ヘルススコア

ヘルススコアは以下の式で計算されます：

```
health_score = active_ratio - stale_ratio * 2
```

- **0.8以上**: ✅ 良好
- **0.5-0.8**: ⚠️ 注意
- **0.5未満**: ❌ 要確認

## 📄 サマリーレポート

Markdown形式のレポートを生成：

- 全体統計
- 役割別ステータス
- 詳細一覧
- ヘルススコア

レポートはダウンロード可能です。

## 🔍 フィルター機能

サイドバーで表示する役割を選択：
- 👷 Worker (Clarify)
- 🏗️ Builder (Commit)
- 🔍 Scout (Inspector)
- 👑 Queen (Reviewer)
- ⚡ Optimizer
- ❓ Other

## ⚙️ カスタマイズ

### 役割マッピングの追加

`swarm_log_viewer.py`の`ROLE_MAPPING`に追加：

```python
self.ROLE_MAPPING = {
    "worker": ["clarify"],
    "builder": ["commit"],
    "scout": ["inspector"],
    "queen": ["reviewer"],
    "optimizer": ["optimizer"],
    "new_role": ["new_keyword"],
}
```

## 📝 ログ出力の特徴

### 構造化されたログ表示

`print_status_log()`メソッドを使用すると、以下の情報が分かりやすく表示されます：

1. **全体統計**: 総Mini数、平均レイテンシ、平均稼働時間
2. **ステータス別**: active/idle/staleの数
3. **役割別ステータス**: 各役割の詳細情報
   - 総数、アクティブ数、アイドル数、異常数
   - 平均レイテンシ、平均稼働時間
   - ヘルススコアと警告メッセージ
4. **異常Mini詳細**: 異常がある場合のみ表示

### ヘルスサマリー

`get_health_summary()`メソッドで、全体のヘルス状況を素早く確認できます：

- 全体ヘルススコア（0.0-1.0）
- ヘルスレベル（良好/注意/要確認）
- 役割別のヘルス状況

## 🎯 まとめ

- ✅ 役割別分類: Worker/Builder/Scout/Queen/Optimizer
- ✅ パフォーマンスメトリクス: レイテンシ、稼働時間
- ✅ ヘルススコア: 自動計算
- ✅ サマリーレポート: Markdown形式
- ✅ リアルタイム更新: 自動リフレッシュ
- ✅ フィルター機能: 役割別表示
- ✅ **CLIログ出力**: 構造化された分かりやすいログ表示（新機能）
- ✅ **ヘルスサマリー**: 素早いヘルス状況確認（新機能）

これにより、アリ構造がちゃんと動いているか一目で確認できます！🐜

