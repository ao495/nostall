# 🧠 Self-Audit機能 動作確認ガイド

## 📋 概要

NoStallの思考トレース（ReasoningLog）を解析して、自己評価スコアを算出する機能です。

## 🚀 起動手順

### 1. サービス起動（4つのターミナル）

```bash
# ターミナル1: Commander
cd Desktop/gemini_test/compression_project
uvicorn no_stall_ai.no_stall.commander:app --port 8200 --reload

# ターミナル2: ReasoningLogMini
uvicorn no_stall_ai.no_stall.minis.reasoning_log_mini.service:app --port 8310 --reload

# ターミナル3: Self-AuditMini
uvicorn no_stall_ai.no_stall.minis.self_audit_mini.service:app --port 8311 --reload

# ターミナル4: Viewer (Streamlit)
streamlit run no_stall_ai/no_stall/dashboards/reasoning_log_viewer.py
```

### 2. ブラウザで確認

- Viewer: http://localhost:8501
- Commander: http://localhost:8200/docs
- ReasoningLogMini: http://localhost:8310/docs
- Self-AuditMini: http://localhost:8311/docs

## 🧪 動作確認

### 方法1: 自動テストスクリプト

**Windows (PowerShell):**
```powershell
.\test_self_audit.ps1
```

**Linux/Mac:**
```bash
chmod +x test_self_audit.sh
./test_self_audit.sh
```

### 方法2: 手動実行

```bash
# Plan: ClarifyMini
curl -X POST "http://127.0.0.1:8200/commander/clarify" \
  -H "Content-Type: application/json" \
  -d '{"text":"ログテスト","operation":"summarize"}'

# Do: ExecutionMini
curl -X POST "http://127.0.0.1:8200/commander/execute/speculative" \
  -H "Content-Type: application/json" \
  -d '{"payload":{"input":"PDCAテスト"},"draft_engine":"local","n_candidates":2,"adaptive":true}'

# Check: MetaAuditMini
curl -X POST "http://127.0.0.1:8200/commander/audit/save_calibration" \
  -H "Content-Type: application/json" \
  -d '{"alpha":0.4}'

# Act: CommitMini
curl -X POST "http://127.0.0.1:8200/commander/commit" \
  -H "Content-Type: application/json" \
  -d '{"text":"設定更新","operation":"update"}'
```

### 方法3: Self-Audit直接実行

```bash
curl "http://127.0.0.1:8311/self_audit/analyze?days=1"
```

## 📊 確認ポイント

### Viewerでの確認

1. **Reasoning Log Viewer**を開く
2. ページ下部の **「📊 Self-Audit（自己再評価）」** セクションを確認
3. 以下のメトリクスが表示されることを確認：

| 指標 | 目安値 | 判定 |
|------|--------|------|
| 一貫性スコア | 0.7〜1.0 | 安定している |
| ドリフト率 | 0〜0.3 | 思考ブレ少ない |
| インサイト密度 | 0.6〜0.9 | 深い思考 |
| 改善トレンド | 正の値 | 成功率上昇傾向 |
| 総合スコア | 0.7〜1.0 | 良好 |

### ログファイルの確認

```bash
# ログファイルの場所
cat no_stall_ai/no_stall/minis/reasoning_log_mini/reasoning_logs/$(date +%Y-%m-%d).jsonl

# 最新のログを確認
tail -5 no_stall_ai/no_stall/minis/reasoning_log_mini/reasoning_logs/$(date +%Y-%m-%d).jsonl
```

## 🔍 トラブルシューティング

### Self-AuditMiniに接続できない

- Self-AuditMiniが起動しているか確認: `curl http://127.0.0.1:8311/self_audit/health`
- ポート8311が使用中でないか確認

### ログが生成されない

- ReasoningLogMiniが起動しているか確認: `curl http://127.0.0.1:8310/reasoning/health`
- Commanderが正常に動作しているか確認: `curl http://127.0.0.1:8200/docs`

### スコアが0.0になる

- ログが十分に生成されているか確認（最低10件以上推奨）
- 解析期間（days）を調整してみる

## 📈 次のステップ

動作確認が完了したら、以下に進めます：

1. **過去比較レポート**: 時系列での進化を可視化
2. **思考パターン分析**: 成功パターンと失敗パターンの抽出
3. **自動改善提案**: スコアに基づいた改善提案の生成

