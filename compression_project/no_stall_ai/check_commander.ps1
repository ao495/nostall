# Commander の実際のファイルパスとエンドポイントを確認するスクリプト

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Commander ファイルパス確認" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Python のパス確認
Write-Host "[1/4] Python のパス:" -ForegroundColor Yellow
$pythonPath = (Get-Command python).Source
Write-Host "   $pythonPath"
Write-Host ""

# Commander が読み込んでいるファイルのパス確認
Write-Host "[2/4] Commander が読み込んでいるファイルのパス:" -ForegroundColor Yellow
python -c @"
import sys
import inspect
try:
    import no_stall_ai.no_stall.commander as commander_module
    file_path = inspect.getfile(commander_module)
    print(f'   {file_path}')
    
    # ファイルが存在するか確認
    import os
    if os.path.exists(file_path):
        print('   ✅ ファイルは存在します')
    else:
        print('   ❌ ファイルが存在しません！')
    
    # app オブジェクトの確認
    if hasattr(commander_module, 'app'):
        app = commander_module.app
        routes = [route for route in app.routes]
        print(f'   ✅ FastAPI app オブジェクトが見つかりました')
        print(f'   登録されているルート数: {len(routes)}')
        
        # /commander/execute_python の存在確認
        execute_python_routes = [
            route for route in routes 
            if hasattr(route, 'path') and '/commander/execute_python' in route.path
        ]
        
        if execute_python_routes:
            print('   ✅ /commander/execute_python エンドポイントが見つかりました:')
            for route in execute_python_routes:
                methods = route.methods if hasattr(route, 'methods') else set()
                print(f'      - {route.path} {methods}')
        else:
            print('   ❌ /commander/execute_python エンドポイントが見つかりませんでした')
            print('   登録されている /commander/* エンドポイント:')
            commander_routes = [
                route for route in routes 
                if hasattr(route, 'path') and route.path.startswith('/commander/')
            ]
            for route in commander_routes[:10]:  # 最初の10個だけ表示
                methods = route.methods if hasattr(route, 'methods') else set()
                print(f'      - {route.path} {methods}')
    else:
        print('   ❌ FastAPI app オブジェクトが見つかりません')
except Exception as e:
    print(f'   ❌ エラー: {e}')
    import traceback
    traceback.print_exc()
"@

Write-Host ""

# OpenAPI JSON の確認
Write-Host "[3/4] OpenAPI JSON からエンドポイントを確認:" -ForegroundColor Yellow
try {
    $openapiUrl = "http://127.0.0.1:8200/openapi.json"
    $openapi = Invoke-RestMethod -Uri $openapiUrl -Method GET -ErrorAction Stop
    
    $executePythonPath = "/commander/execute_python"
    if ($openapi.paths.PSObject.Properties.Name -contains $executePythonPath) {
        Write-Host "   ✅ $executePythonPath が OpenAPI に登録されています" -ForegroundColor Green
        $pathInfo = $openapi.paths.$executePythonPath
        Write-Host "   メソッド: $($pathInfo.PSObject.Properties.Name -join ', ')"
    } else {
        Write-Host "   ❌ $executePythonPath が OpenAPI に登録されていません" -ForegroundColor Red
        Write-Host "   登録されている /commander/* エンドポイント:"
        $commanderPaths = $openapi.paths.PSObject.Properties.Name | Where-Object { $_ -like "/commander/*" }
        foreach ($path in $commanderPaths) {
            Write-Host "      - $path"
        }
    }
} catch {
    Write-Host "   ⚠️  OpenAPI JSON の取得に失敗しました: $($_.Exception.Message)" -ForegroundColor Yellow
    Write-Host "   Commander が起動していない可能性があります"
}

Write-Host ""

# 実際のエンドポイントテスト
Write-Host "[4/4] 実際のエンドポイントをテスト:" -ForegroundColor Yellow
try {
    $testUrl = "http://127.0.0.1:8200/commander/execute_python"
    $testBody = @{
        text = "test"
    } | ConvertTo-Json
    
    try {
        $response = Invoke-WebRequest -Uri $testUrl -Method POST -ContentType "application/json" -Body $testBody -ErrorAction Stop
        Write-Host "   ✅ エンドポイントは応答しました (Status: $($response.StatusCode))" -ForegroundColor Green
    } catch {
        if ($_.Exception.Response.StatusCode -eq 404) {
            Write-Host "   ❌ 404 Not Found - エンドポイントが登録されていません" -ForegroundColor Red
        } else {
            Write-Host "   ⚠️  エラー: $($_.Exception.Message)" -ForegroundColor Yellow
        }
    }
} catch {
    Write-Host "   ⚠️  テストに失敗しました: $($_.Exception.Message)" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "確認完了" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan










