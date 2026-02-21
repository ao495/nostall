# AutoTuner Daemon 起動スクリプト
# NoStall の自動進化モードを開始

Write-Host "============================================================"
Write-Host "Starting NoStall AutoTuner Daemon"
Write-Host "============================================================"
Write-Host ""
Write-Host "This will continuously optimize routing based on metrics."
Write-Host "Press Ctrl+C to stop."
Write-Host ""

# UTF-8 環境に統一（文字化け対策）
$env:PYTHONIOENCODING = "utf-8"
chcp 65001 | Out-Null

# デフォルト間隔は60秒（--interval で変更可能）
$interval = if ($args.Count -gt 0) { $args[0] } else { 60 }

python -m no_stall_ai.no_stall.autotuner.auto_daemon --interval $interval














