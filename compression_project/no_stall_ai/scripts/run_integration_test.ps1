# run_integration_test.ps1
# Factory Layer統合テスト実行スクリプト

Write-Host "`n=== Factory Layer統合テスト実行 ===" -ForegroundColor Cyan
Write-Host ""

# 1. Commander APIの起動確認
Write-Host "[Step 1] Commander APIの起動確認..." -ForegroundColor Yellow
try {
    $response = Invoke-WebRequest -Uri "http://localhost:8000/health" -TimeoutSec 3 -UseBasicParsing
    if ($response.StatusCode -eq 200) {
        Write-Host "✅ Commander APIは起動しています" -ForegroundColor Green
    } else {
        Write-Host "❌ Commander APIが正常に応答していません" -ForegroundColor Red
        Write-Host "`n次のコマンドでCommander APIを起動してください:" -ForegroundColor Yellow
        Write-Host "  uvicorn no_stall.commander_api:app --host 0.0.0.0 --port 8000" -ForegroundColor Cyan
        exit 1
    }
} catch {
    Write-Host "❌ Commander APIが起動していません" -ForegroundColor Red
    Write-Host "`n次のコマンドでCommander APIを起動してください:" -ForegroundColor Yellow
    Write-Host "  uvicorn no_stall.commander_api:app --host 0.0.0.0 --port 8000" -ForegroundColor Cyan
    Write-Host "`n別のターミナルで起動した後、このスクリプトを再実行してください。" -ForegroundColor Yellow
    exit 1
}

# 2. テストパッケージの確認（オプション）
Write-Host "`n[Step 2] テストパッケージの確認..." -ForegroundColor Yellow
if (Test-Path "test_packages\test_mini") {
    Write-Host "✅ テストパッケージが存在します" -ForegroundColor Green
} else {
    Write-Host "⚠️  テストパッケージが存在しません（一部テストがスキップされます）" -ForegroundColor Yellow
    Write-Host "   作成する場合は: python scripts/create_test_package.py" -ForegroundColor Cyan
}

# 3. 統合テストの実行
Write-Host "`n[Step 3] 統合テストを実行します..." -ForegroundColor Yellow
Write-Host ""

python scripts/test_factory_layer_integration.py

$exitCode = $LASTEXITCODE

Write-Host ""
if ($exitCode -eq 0) {
    Write-Host "✅ 統合テストが正常に完了しました！" -ForegroundColor Green
} else {
    Write-Host "❌ 統合テストでエラーが発生しました" -ForegroundColor Red
}

exit $exitCode



