# PowerShell起動スクリプト: アリ構造ログビューアー

# UTF-8 環境に統一
$env:PYTHONIOENCODING = "utf-8"
chcp 65001 | Out-Null

Write-Host "============================================================"
Write-Host "Starting Swarm Log Viewer"
Write-Host "============================================================"
Write-Host ""

streamlit run swarm_log_viewer_gui.py --server.port 8503 --server.address 127.0.0.1












