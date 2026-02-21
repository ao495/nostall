# PowerShell起動スクリプト: project_map_mini
# ProjectMap Mini Service - プロジェクト構造スキャン・マップ生成サービス

# プロジェクトルートに移動
cd $PSScriptRoot\..

$env:PROJECT_ROOT = $PWD.Path
$env:MINI_ID = "project_map_mini"
$env:MINI_PORT = "8302"

Write-Host "============================================================"
Write-Host "Starting ProjectMap Mini on port 8302"
Write-Host "Project Root: $env:PROJECT_ROOT"
Write-Host "============================================================"

uvicorn no_stall_ai.no_stall.mini_services.project_map_mini:app `
    --host 127.0.0.1 `
    --port 8302 `
    --reload

