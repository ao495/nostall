# B（ZeroTokenRouter協力推論）の動作テストスクリプト
# 
# テスト内容:
# 1. 単独Mini vs 複数Mini（協力）の違いを比べる
# 2. 統合戦略（weighted_majority / best_confidence / consensus）の違いを見る
# 3. 片方のMiniが沈んだ時の挙動を見る

$CommanderUrl = "http://127.0.0.1:8200"
$HubUrl = "http://127.0.0.1:8100"

Write-Host "=== B（ZeroTokenRouter協力推論）テスト ===" -ForegroundColor Cyan
Write-Host ""

# テスト1: 単独Mini vs 複数Mini（協力）の違い
Write-Host "--- テスト1: 単独Mini vs 複数Mini（協力）の違い ---" -ForegroundColor Yellow

$testRequest = @{
    op = "clarify"
    intent = "test_summarize"
    args = @{
        text = "PortWatchMiniのログ整理用に、今回のエラー原因を箇条書きで要約して"
    }
} | ConvertTo-Json -Depth 5

Write-Host "A: 従来（単独Mini）" -ForegroundColor Green
$singleResult = Invoke-RestMethod -Uri "$CommanderUrl/zero_token/route" -Method POST -Body $testRequest -ContentType "application/json"
Write-Host "  Response: $($singleResult.response.result)" -ForegroundColor Gray
Write-Host "  Confidence: $($singleResult.response.confidence)" -ForegroundColor Gray
Write-Host "  Next: $($singleResult.response.next)" -ForegroundColor Gray
Write-Host "  Integration Used: $($singleResult.integration_used)" -ForegroundColor Gray
Write-Host ""

Write-Host "B: 協力推論ON（weighted_majority, 3候補）" -ForegroundColor Green
$cooperationResult = Invoke-RestMethod -Uri "$CommanderUrl/zero_token/route?use_integration=true&integration_strategy=weighted_majority&multi_candidates=3" -Method POST -Body $testRequest -ContentType "application/json"
Write-Host "  Response: $($cooperationResult.response.result)" -ForegroundColor Gray
Write-Host "  Confidence: $($cooperationResult.response.confidence)" -ForegroundColor Gray
Write-Host "  Next: $($cooperationResult.response.next)" -ForegroundColor Gray
Write-Host "  Integration Used: $($cooperationResult.integration_used)" -ForegroundColor Gray
Write-Host "  Candidates Count: $($cooperationResult.candidates_count)" -ForegroundColor Gray
Write-Host ""

# テスト2: 統合戦略の違い
Write-Host "--- テスト2: 統合戦略の違い ---" -ForegroundColor Yellow

$strategies = @("weighted_majority", "best_confidence", "consensus")

foreach ($strategy in $strategies) {
    Write-Host "戦略: $strategy" -ForegroundColor Green
    $result = Invoke-RestMethod -Uri "$CommanderUrl/zero_token/route?use_integration=true&integration_strategy=$strategy&multi_candidates=3" -Method POST -Body $testRequest -ContentType "application/json"
    Write-Host "  Response: $($result.response.result)" -ForegroundColor Gray
    Write-Host "  Confidence: $($result.response.confidence)" -ForegroundColor Gray
    Write-Host "  Next: $($result.response.next)" -ForegroundColor Gray
    Write-Host ""
}

# テスト3: Hubから複数候補を取得
Write-Host "--- テスト3: Hubから複数候補を取得 ---" -ForegroundColor Yellow

$hubResult = Invoke-RestMethod -Uri "$HubUrl/hub/select_multi?role=clarification_specialist&limit=3" -Method GET
Write-Host "  Status: $($hubResult.status)" -ForegroundColor Gray
Write-Host "  Count: $($hubResult.count)" -ForegroundColor Gray
if ($hubResult.candidates) {
    foreach ($candidate in $hubResult.candidates) {
        Write-Host "    - $($candidate.mini_id)" -ForegroundColor Gray
    }
}
Write-Host ""

Write-Host "=== テスト完了 ===" -ForegroundColor Cyan



