@echo off
REM BAT起動スクリプト: mini_clarify_001
REM 自動生成されたスクリプト - 手動編集可能

set MINI_ID=mini_clarify_001
set MINI_PORT=8101
set NOSTALL_URL=http://127.0.0.1:8100

echo ============================================================
echo Starting mini_clarify_001 on port 8101
echo ============================================================

python -m uvicorn no_stall_ai.no_stall.mini_services.mini_clarify_001:app --host 127.0.0.1 --port 8101
