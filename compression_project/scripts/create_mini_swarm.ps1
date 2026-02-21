# PowerShellスクリプト: Mini大量生成
# Mini10体/50体構成を作成

# UTF-8 環境に統一
$env:PYTHONIOENCODING = "utf-8"
chcp 65001 | Out-Null

Write-Host "============================================================"
Write-Host "Mini大量生成スクリプト"
Write-Host "============================================================"
Write-Host ""

# 引数解析
$template = $args[0]
if (-not $template) {
    Write-Host "使用方法:"
    Write-Host "  .\create_mini_swarm.ps1 template10   # Mini10体構成"
    Write-Host "  .\create_mini_swarm.ps1 swarm50      # Mini50体構成"
    Write-Host "  .\create_mini_swarm.ps1 custom       # カスタム構成"
    exit 1
}

# Pythonスクリプトを実行
$scriptPath = Join-Path $PSScriptRoot ".." "create_mini_swarm.py"

python $scriptPath --template $template












