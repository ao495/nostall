# PowerShell起動スクリプト: dependency_graph_mini
# Dependency Graph Mini Service - importグラフ可視化サービス

# プロジェクトルートに移動
cd $PSScriptRoot\..

$env:PROJECT_ROOT = $PWD.Path
$env:MINI_ID = "dependency_graph_mini"
$env:MINI_PORT = "8304"

Write-Host "============================================================"
Write-Host "Starting Dependency Graph Mini on port 8304"
Write-Host "Project Root: $env:PROJECT_ROOT"
Write-Host "============================================================"

uvicorn no_stall_ai.no_stall.mini_services.dependency_graph_mini:app `
    --host 127.0.0.1 `
    --port 8304 `
    --reload













