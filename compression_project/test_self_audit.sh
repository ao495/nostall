#!/bin/bash
# Self-Audit動作確認用スクリプト

echo "🧠 Self-Audit動作確認スクリプト"
echo "================================"
echo ""

# プロジェクトルートに移動
cd "$(dirname "$0")"

echo "📝 ステップ1: ログ生成テスト"
echo "----------------------------"

# Plan: ClarifyMini
echo "1️⃣ ClarifyMini (Plan)..."
curl -X POST "http://127.0.0.1:8200/commander/clarify" \
  -H "Content-Type: application/json" \
  -d '{"text":"ログテスト","operation":"summarize"}' \
  -s -o /dev/null -w "Status: %{http_code}\n"

sleep 1

# Do: ExecutionMini
echo "2️⃣ ExecutionMini (Do)..."
curl -X POST "http://127.0.0.1:8200/commander/execute/speculative" \
  -H "Content-Type: application/json" \
  -d '{"payload":{"input":"PDCAテスト"},"draft_engine":"local","n_candidates":2,"adaptive":true}' \
  -s -o /dev/null -w "Status: %{http_code}\n"

sleep 1

# Check: MetaAuditMini
echo "3️⃣ MetaAuditMini (Check)..."
curl -X POST "http://127.0.0.1:8200/commander/audit/save_calibration" \
  -H "Content-Type: application/json" \
  -d '{"alpha":0.4}' \
  -s -o /dev/null -w "Status: %{http_code}\n"

sleep 1

# Act: CommitMini
echo "4️⃣ CommitMini (Act)..."
curl -X POST "http://127.0.0.1:8200/commander/commit" \
  -H "Content-Type: application/json" \
  -d '{"text":"設定更新","operation":"update"}' \
  -s -o /dev/null -w "Status: %{http_code}\n"

echo ""
echo "✅ ログ生成完了"
echo ""
echo "📊 ステップ2: Self-Audit実行"
echo "----------------------------"

sleep 2

# Self-Audit実行
echo "Self-Audit分析を実行中..."
curl -X GET "http://127.0.0.1:8311/self_audit/analyze?days=1" \
  -H "Content-Type: application/json" \
  -s | python3 -m json.tool

echo ""
echo "✅ 動作確認完了"
echo ""
echo "💡 次のステップ:"
echo "   streamlit run no_stall_ai/no_stall/dashboards/reasoning_log_viewer.py"
echo "   でViewerを開いて、Self-Auditセクションを確認してください"

