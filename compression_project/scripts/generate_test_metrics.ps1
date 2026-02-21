# テストメトリクス生成スクリプト
# パイプラインに実弾を流してメトリクスを生成

Write-Host "============================================================"
Write-Host "Generating test metrics (10 requests)"
Write-Host "============================================================"

for ($i = 1; $i -le 10; $i++) {
    $body = @{
        text = "これはテストリクエスト $i です"
        operation = "summarize"
    } | ConvertTo-Json
    
    try {
        $response = irm "http://127.0.0.1:8200/commander/run" `
            -Method POST `
            -ContentType "application/json" `
            -Body $body
        
        Write-Host "[$i/10] Request sent successfully"
    } catch {
        Write-Host "[$i/10] Request failed: $_" -ForegroundColor Red
    }
    
    Start-Sleep -Milliseconds 200
}

Write-Host "============================================================"
Write-Host "Test metrics generation completed"
Write-Host "============================================================"














