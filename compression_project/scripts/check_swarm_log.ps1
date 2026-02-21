# PowerShell起動スクリプト: アリ構造ログ確認

Write-Host "🐜 アリ構造ログ確認ツールを起動中..." -ForegroundColor Cyan

# プロジェクトルートに移動
$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptPath
Set-Location $projectRoot

# Pythonスクリプトを実行
python scripts/check_swarm_log.py

Write-Host ""
Write-Host "✅ 完了" -ForegroundColor Green












