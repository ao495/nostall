# Self-Audit動作確認用スクリプト (PowerShell版)

Write-Host "🧠 Self-Audit動作確認スクリプト" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan
Write-Host ""

# プロジェクトルートに移動
$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $scriptPath

Write-Host "📝 ステップ1: ログ生成テスト" -ForegroundColor Yellow
Write-Host "----------------------------" -ForegroundColor Yellow

# Plan: ClarifyMini
Write-Host "1️⃣ ClarifyMini (Plan)..." -ForegroundColor Green
try {
    $response = Invoke-RestMethod -Uri "http://127.0.0.1:8200/commander/clarify" `
        -Method POST `
        -ContentType "application/json" `
        -Body '{"text":"ログテスト","operation":"summarize"}'
    Write-Host "   ✅ 成功" -ForegroundColor Green
} catch {
    Write-Host "   ❌ 失敗: $_" -ForegroundColor Red
}

Start-Sleep -Seconds 1

# Do: ExecutionMini
Write-Host "2️⃣ ExecutionMini (Do)..." -ForegroundColor Green
try {
    $response = Invoke-RestMethod -Uri "http://127.0.0.1:8200/commander/execute/speculative" `
        -Method POST `
        -ContentType "application/json" `
        -Body '{"payload":{"input":"PDCAテスト"},"draft_engine":"local","n_candidates":2,"adaptive":true}'
    Write-Host "   ✅ 成功" -ForegroundColor Green
} catch {
    Write-Host "   ❌ 失敗: $_" -ForegroundColor Red
}

Start-Sleep -Seconds 1

# Check: MetaAuditMini
Write-Host "3️⃣ MetaAuditMini (Check)..." -ForegroundColor Green
try {
    $response = Invoke-RestMethod -Uri "http://127.0.0.1:8200/commander/audit/save_calibration" `
        -Method POST `
        -ContentType "application/json" `
        -Body '{"alpha":0.4}'
    Write-Host "   ✅ 成功" -ForegroundColor Green
} catch {
    Write-Host "   ❌ 失敗: $_" -ForegroundColor Red
}

Start-Sleep -Seconds 1

# Act: CommitMini
Write-Host "4️⃣ CommitMini (Act)..." -ForegroundColor Green
try {
    $response = Invoke-RestMethod -Uri "http://127.0.0.1:8200/commander/commit" `
        -Method POST `
        -ContentType "application/json" `
        -Body '{"text":"設定更新","operation":"update"}'
    Write-Host "   ✅ 成功" -ForegroundColor Green
} catch {
    Write-Host "   ❌ 失敗: $_" -ForegroundColor Red
}

Write-Host ""
Write-Host "✅ ログ生成完了" -ForegroundColor Green
Write-Host ""
Write-Host "📊 ステップ2: Self-Audit実行" -ForegroundColor Yellow
Write-Host "----------------------------" -ForegroundColor Yellow

Start-Sleep -Seconds 2

# Self-Audit実行
Write-Host "Self-Audit分析を実行中..." -ForegroundColor Cyan
try {
    $auditResult = Invoke-RestMethod -Uri "http://127.0.0.1:8311/self_audit/analyze?days=1" `
        -Method GET `
        -ContentType "application/json"
    
    Write-Host ""
    Write-Host "📊 Self-Audit結果:" -ForegroundColor Cyan
    Write-Host "   総ログ数: $($auditResult.total_logs)" -ForegroundColor White
    Write-Host "   一貫性スコア: $($auditResult.scores.consistency_score)" -ForegroundColor White
    Write-Host "   ドリフト率: $($auditResult.scores.drift_rate)" -ForegroundColor White
    Write-Host "   インサイト密度: $($auditResult.scores.insight_density)" -ForegroundColor White
    Write-Host "   改善トレンド: $($auditResult.scores.improvement_trend)" -ForegroundColor White
    Write-Host "   総合スコア: $($auditResult.scores.overall_score)" -ForegroundColor White
    Write-Host ""
    Write-Host "   ✅ 成功" -ForegroundColor Green
} catch {
    Write-Host "   ❌ 失敗: $_" -ForegroundColor Red
    Write-Host "   💡 Self-AuditMiniが起動しているか確認してください" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "✅ 動作確認完了" -ForegroundColor Green
Write-Host ""
Write-Host "💡 次のステップ:" -ForegroundColor Cyan
Write-Host "   streamlit run no_stall_ai/no_stall/dashboards/reasoning_log_viewer.py" -ForegroundColor White
Write-Host "   でViewerを開いて、Self-Auditセクションを確認してください" -ForegroundColor White

