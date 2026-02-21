# NoStall Mini群 進化可視化ツール

NoStall Mini群の進化を可視化・分析する3つのツールです。

## 📜 1. 進化タイムライン（Evolution Timeline Viewer）

Miniたちの進化の歴史を時系列で表示します。

### 使い方

```bash
# 過去24時間のタイムラインを表示
python scripts/evolution_timeline_viewer.py

# 過去12時間のタイムラインを表示
python scripts/evolution_timeline_viewer.py --window-hours 12

# 特定のイベントタイプのみ表示
python scripts/evolution_timeline_viewer.py --event-types generation,mutation,elo

# 特定のMiniのタイムラインを表示
python scripts/evolution_timeline_viewer.py --mini-id mini_clarify_001

# Miniごとにグループ化して表示
python scripts/evolution_timeline_viewer.py --group-by-mini

# 統計情報のみ表示
python scripts/evolution_timeline_viewer.py --stats-only
```

### 表示される情報

- 🌟 新世代誕生
- 🧬 変異
- 💫 相性発見
- ⭐ ELOレート変化
- 😴 疲労変化
- 💀 淘汰
- 📈 適応度変化
- ❄️ クールダウン

## 🔥 2. スウォームヒートマップ（Swarm Heatmap Viewer）

Miniたちの生態を可視化します。

### 使い方

```bash
# マトリクス形式で表示（デフォルト）
python scripts/swarm_heatmap_viewer.py

# 詳細統計を表示
python scripts/swarm_heatmap_viewer.py --view detailed

# 視覚化表示（カウント）
python scripts/swarm_heatmap_viewer.py --view visual --metric count

# 視覚化表示（成功率）
python scripts/swarm_heatmap_viewer.py --view visual --metric success_rate

# 視覚化表示（疲労）
python scripts/swarm_heatmap_viewer.py --view visual --metric fatigue
```

### 表示される情報

- Mini × Operation の実行回数
- 成功率
- 負荷
- 疲労度
- ELOレート

## 🔍 3. Router自己分析（Router Self-Diagnostic）

Router自身が自分の判断を振り返り、学習する仕組みを可視化します。

### 使い方

```bash
# サマリー表示（デフォルト）
python scripts/router_self_diagnostic.py

# 詳細表示
python scripts/router_self_diagnostic.py --view detailed

# 改善推奨を表示
python scripts/router_self_diagnostic.py --view recommendations

# 過去12時間のデータを分析
python scripts/router_self_diagnostic.py --window-hours 12
```

### 表示される情報

- 総判断回数
- 成功率・エラー率
- 判断精度（最適なMiniを選択できたか）
- Operation別統計
- Mini選択統計
- 改善推奨

## 📊 APIエンドポイント

これらのツールは以下のAPIエンドポイントを使用します：

- `GET /api/evolution/timeline` - 進化タイムライン
- `GET /api/swarm/heatmap` - スウォームヒートマップ
- `GET /api/router/diagnostic` - Router自己分析

## 🎯 使用例

### 進化の流れを追跡

```bash
# 1. タイムラインで進化の流れを確認
python scripts/evolution_timeline_viewer.py --group-by-mini

# 2. ヒートマップでMiniの活躍状況を確認
python scripts/swarm_heatmap_viewer.py --view detailed

# 3. Routerの判断精度を確認
python scripts/router_self_diagnostic.py --view detailed
```

### 問題の特定

```bash
# 1. Routerの判断精度が低い場合
python scripts/router_self_diagnostic.py --view recommendations

# 2. 特定のOperationで問題がある場合
python scripts/swarm_heatmap_viewer.py --view visual --metric success_rate

# 3. 疲労が溜まっているMiniを確認
python scripts/swarm_heatmap_viewer.py --view visual --metric fatigue
```

## 🔧 前提条件

- Hub APIが起動していること（`http://127.0.0.1:8100`）
- Python 3.8以上
- `requests` ライブラリがインストールされていること

## 📝 注意事項

- これらのツールはHub APIからデータを取得するため、Hub APIが起動している必要があります
- データが存在しない場合、適切なメッセージが表示されます
- 時間ウィンドウを長くすると、処理時間が増加する可能性があります












