# ボトルネック解析・改善提案システムガイド

## 🎯 概要

ボトルネック解析Miniと改善提案Miniの連携システム。
Commanderに改善提案を提供し、システム全体の最適化を支援します。

## 📦 構成要素

### 1. Bottleneck Analyzer Mini (`bottleneck_analyzer_mini.py`)
- CPU/メモリ/I/Oボトルネック検出
- Mini間通信のボトルネック検出
- パフォーマンス分析
- 深刻度判定（critical/warning/normal）

### 2. Improvement Mini (`improvement_mini.py`)
- ボトルネック解析結果に基づく改善提案生成
- 具体的な改善アクションの提案
- 自動改善計画の作成
- 優先度と影響度の評価

### 3. Commander統合 (`commander_enhanced.py`)
- ボトルネック解析の取得
- 改善提案の取得
- 改善計画の取得
- 統合メソッド `analyze_and_suggest()`

## 🚀 使い方

### 1. Miniサービスを起動

```powershell
# Bottleneck Analyzer Mini
pwsh -ExecutionPolicy Bypass -File scripts/run_bottleneck_analyzer.ps1

# Improvement Mini
pwsh -ExecutionPolicy Bypass -File scripts/run_improvement_mini.ps1
```

または

```bash
uvicorn no_stall_ai.no_stall.mini_services.bottleneck_analyzer_mini:app --host 127.0.0.1 --port 8400
uvicorn no_stall_ai.no_stall.mini_services.improvement_mini:app --host 127.0.0.1 --port 8401
```

### 2. Commanderから使用

```python
from no_stall_ai.no_stall.commander_enhanced import EnhancedCommander

commander = EnhancedCommander()

# ボトルネック解析と改善提案を取得
result = commander.analyze_and_suggest(current_mini_count=50)

# 解析結果
analysis = result["analysis"]
bottlenecks = analysis["bottlenecks"]
severity = analysis["severity"]

# 改善提案
improvements = result["improvements"]
improvement_list = improvements["improvements"]

# 改善計画
plan = result["plan"]
steps = plan["plan"]["steps"]
```

### 3. GUIから使用

```powershell
streamlit run nostall_mini_gui.py
```

サイドバーの「🔍 ボトルネック解析実行」ボタンをクリック

## 🔍 ボトルネック検出の種類

### システムレベル
- **CPU使用率**: 85%以上でcritical、70%以上でwarning
- **CPU負荷分散**: コア間の負荷が不均等な場合
- **メモリ使用率**: 90%以上でcritical、80%以上でwarning
- **ディスク使用率**: 90%以上でcritical、80%以上でwarning

### Mini間通信
- **レイテンシ**: 1000ms以上でcritical、500ms以上でwarning
- **異常Mini**: 20%以上がstaleでcritical、10%以上でwarning
- **アイドル率**: 80%以上がidleでwarning（リソース未活用）

## 💡 改善提案の種類

### 自動適用可能
- Mini数の削減（CPU/メモリ負荷が高い場合）
- メモリクリーンアップ
- 異常Miniの再起動
- タスク分散の最適化
- アイドルMiniの削減

### 手動確認が必要
- CPU集約的タスクの最適化
- ネットワーク設定の最適化
- ログ調査
- 設定変更

## 📊 APIエンドポイント

### Bottleneck Analyzer Mini (Port 8400)

```bash
# ボトルネック解析
POST /api/analyze
{
  "include_mini_metrics": true,
  "include_system_metrics": true,
  "include_io_metrics": true
}

# ステータス取得
GET /api/status
```

### Improvement Mini (Port 8401)

```bash
# 改善提案生成
POST /api/improve
{
  "bottlenecks": [...],
  "current_config": {...}
}

# 改善計画作成
POST /api/plan
{
  "bottlenecks": [...],
  "current_config": {...},
  "auto_apply": false
}

# ステータス取得
GET /api/status
```

## 🔄 ワークフロー

1. **Bottleneck Analyzer Mini**がシステムを解析
2. ボトルネックを検出・分類
3. **Improvement Mini**が改善提案を生成
4. **Commander**が改善提案を受け取り
5. 自動適用可能な改善を実行（オプション）
6. 手動確認が必要な改善を提示

## ⚙️ 設定

### 閾値の調整

`bottleneck_analyzer_mini.py`の`thresholds`を調整：

```python
self.thresholds = {
    "cpu_critical": 85.0,
    "cpu_warning": 70.0,
    "memory_critical": 90.0,
    "memory_warning": 80.0,
    # ...
}
```

### 改善ルールの追加

`improvement_mini.py`の`improvement_rules`に追加：

```python
self.improvement_rules = {
    "new_bottleneck_type": [
        {
            "action": "new_action",
            "description": "新しい改善アクション",
            "priority": "high",
            "impact": "high",
            "auto_applicable": True,
        },
    ],
}
```

## 📈 使用例

### 定期的な監視

```python
import time
from no_stall_ai.no_stall.commander_enhanced import EnhancedCommander

commander = EnhancedCommander()
commander.start_monitoring()

while True:
    result = commander.analyze_and_suggest()
    
    if result["analysis"]["severity"] == "critical":
        print("⚠️ 重大なボトルネックが検出されました")
        print(result["improvements"])
    
    time.sleep(300)  # 5分ごとにチェック
```

### 自動改善の実行

```python
result = commander.analyze_and_suggest(current_mini_count=50)
improvements = result["improvements"]

# 自動適用可能な改善を実行
for improvement in improvements["improvements"]:
    if improvement["auto_applicable"]:
        if improvement["action"] == "reduce_mini_count":
            # Mini数を削減
            details = improvement["details"]
            new_count = details["recommended_count"]
            # Mini数をnew_countに調整
```

## 🎯 まとめ

- ✅ ボトルネック解析Mini: システム全体のボトルネックを検出
- ✅ 改善提案Mini: 具体的な改善アクションを提案
- ✅ Commander統合: 改善提案をCommanderに提供
- ✅ GUI統合: ワンクリックでボトルネック解析
- ✅ 自動改善: 自動適用可能な改善を実行

これにより、システム全体の最適化を自動化できます。












