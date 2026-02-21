# PowerShell起動スクリプト: LLM Detector Mini

# UTF-8 環境に統一
$env:PYTHONIOENCODING = "utf-8"
chcp 65001 | Out-Null

Write-Host "============================================================"
Write-Host "Starting LLM Detector Mini"
Write-Host "============================================================"
Write-Host ""

uvicorn no_stall_ai.no_stall.mini_services.llm_detector_mini:app `
    --host 127.0.0.1 `
    --port 8402












