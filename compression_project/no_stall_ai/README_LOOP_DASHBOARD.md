# NoStall Loop Dashboard

AIループの実行履歴を可視化する Streamlit ベースのダッシュボード

## 機能

### 📈 概要タブ
- ステータス分布（成功/失敗の円グラフ）
- タスクタイプ別の統計

### 🔄 ルート分析タブ
- ルート別成功率（バーチャート）
- ルート別実行回数
- 上位20ルートの可視化

### ⏱️ パフォーマンスタブ
- Miniごとの平均レイテンシ
- ループ実行時間の推移
- ステップ数と実行時間の関係

### 🎯 Confidenceタブ
- Confidence ヒートマップ（ループ×ステップ）
- ステップごとの平均 Confidence 推移

### 📋 詳細ログタブ
- 個別ループの詳細情報
- ステップごとの実行時間チャート
- ステップシーケンスの表示

## 起動方法

```bash
cd C:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai
streamlit run loop_dashboard.py
```

ブラウザで `http://localhost:8501` にアクセス

## 必要なパッケージ

```bash
pip install streamlit plotly pandas
```

## 使い方

1. サイドバーで表示するループ数を調整
2. タスクタイプでフィルタリング可能
3. 各タブで異なる視点からループを分析
4. 詳細ログタブで個別ループの詳細を確認

## データソース

`loop_logs/loop_log_YYYY-MM-DD.jsonl` からログを読み込みます。




