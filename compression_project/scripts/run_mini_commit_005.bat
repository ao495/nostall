@echo off
REM BAT起動スクリプト: mini_commit_005
REM 自動生成されたスクリプト - 手動編集可能

set MINI_ID=mini_commit_005
set MINI_PORT=8015
set NOSTALL_URL=http://127.0.0.1:8100

echo ============================================================
echo Starting mini_commit_005 on port 8015
echo ============================================================

python -m uvicorn no_stall_ai.no_stall.mini_services.mini_commit_005:app --host 127.0.0.1 --port 8015
