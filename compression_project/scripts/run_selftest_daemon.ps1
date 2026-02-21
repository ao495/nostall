# PowerShell起動スクリプト: SelfTest Daemon
# NoStall SelfTest Daemon の起動スクリプト

# UTF-8 環境に統一（文字化け対策）
$env:PYTHONIOENCODING = "utf-8"
chcp 65001 | Out-Null

# 環境変数設定（オプション）
# $env:SELFTEST_INTERVAL = "120"  # テスト間隔（秒）
# $env:WEBHOOK_URL = "https://hooks.slack.com/..."  # Webhook URL
# $env:COMMANDER_URL = "http://127.0.0.1:8200"
# $env:HUB_URL = "http://127.0.0.1:8100"

Write-Host "============================================================"
Write-Host "Starting NoStall SelfTest Daemon"
Write-Host "============================================================"
Write-Host "Interval: $($env:SELFTEST_INTERVAL ?? '60') seconds"
Write-Host "Webhook: $(if ($env:WEBHOOK_URL) { 'Enabled' } else { 'Disabled' })"
Write-Host "============================================================"
Write-Host ""

python -m no_stall_ai.no_stall.selftest.selftest_daemon














