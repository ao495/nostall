# Hello World テストスクリプト
# NoStall Commander の完全自動パイプラインをテスト

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "NoStall Hello World テスト" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

$commanderUrl = "http://127.0.0.1:8200"
$endpoint = "$commanderUrl/commander/execute_python"

Write-Host "[1/3] リクエストを送信しています..." -ForegroundColor Yellow

$body = @{
    text = "pythonでhello worldを出力するコードを書いて実行して"
} | ConvertTo-Json -Depth 10

try {
    $response = Invoke-RestMethod -Uri $endpoint `
        -Method POST `
        -ContentType "application/json; charset=utf-8" `
        -Body $body `
        -ErrorAction Stop
    
    Write-Host "[2/3] レスポンスを受信しました" -ForegroundColor Green
    Write-Host ""
    
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host "結果" -ForegroundColor Cyan
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host ""
    
    # Status
    Write-Host "Status: $($response.status)" -ForegroundColor $(if ($response.status -eq "ok") { "Green" } else { "Red" })
    Write-Host ""
    
    # Intent
    if ($response._meta) {
        Write-Host "Intent: $($response._meta.intent)" -ForegroundColor Cyan
        Write-Host "Reason: $($response._meta.reason)" -ForegroundColor Gray
        Write-Host ""
    }
    
    # Code
    if ($response.code) {
        Write-Host "--- 生成されたコード (サマリー) ---" -ForegroundColor Yellow
        Write-Host $response.code.summary
        Write-Host ""
        
        if ($response.code.full) {
            Write-Host "--- 生成されたコード (全文) ---" -ForegroundColor Yellow
            Write-Host $response.code.full
            Write-Host ""
        }
    }
    
    # Execution
    if ($response.execution) {
        Write-Host "--- 実行結果 ---" -ForegroundColor Yellow
        Write-Host "Attempts: $($response.execution.attempts)" -ForegroundColor $(if ($response.execution.attempts -eq 1) { "Green" } else { "Yellow" })
        Write-Host "Repaired: $($response.execution.repaired)" -ForegroundColor $(if ($response.execution.repaired) { "Yellow" } else { "Green" })
        Write-Host "Success: $($response.execution.success)" -ForegroundColor $(if ($response.execution.success) { "Green" } else { "Red" })
        Write-Host ""
        
        if ($response.execution.stdout) {
            Write-Host "STDOUT:" -ForegroundColor Green
            Write-Host $response.execution.stdout
            Write-Host ""
        }
        
        if ($response.execution.stderr) {
            Write-Host "STDERR:" -ForegroundColor Red
            Write-Host $response.execution.stderr
            Write-Host ""
        }
        
        if ($response.execution.exit_code) {
            Write-Host "Exit Code: $($response.execution.exit_code)" -ForegroundColor $(if ($response.execution.exit_code -eq 0) { "Green" } else { "Red" })
            Write-Host ""
        }
    }
    
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host "[3/3] テスト完了" -ForegroundColor Green
    Write-Host "========================================" -ForegroundColor Cyan
    
    # 成功判定
    $isSuccess = ($response.status -eq "ok") -and 
                 ($response.execution.success -eq $true) -and 
                 ($response.execution.stdout -match "Hello World" -or $response.execution.stdout -match "hello world")
    
    if ($isSuccess) {
        Write-Host ""
        Write-Host "✅ パイプライン完全動作確認！" -ForegroundColor Green
        Write-Host "   NoStall AI は完全体です！" -ForegroundColor Green
    } else {
        Write-Host ""
        Write-Host "⚠️  一部問題があります。ログを確認してください。" -ForegroundColor Yellow
    }
    
} catch {
    Write-Host "[エラー] リクエストに失敗しました" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host ""
    
    if ($_.Exception.Response) {
        $reader = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream())
        $responseBody = $reader.ReadToEnd()
        Write-Host "レスポンス:" -ForegroundColor Red
        Write-Host $responseBody -ForegroundColor Red
    }
}










