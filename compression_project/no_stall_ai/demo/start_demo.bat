@echo off
setlocal
set SCRIPT_DIR=%~dp0
set ROOT=%SCRIPT_DIR%..
if exist "%SCRIPT_DIR%start_demo.py" (
    pushd %ROOT%
    where py >nul 2>&1
    if %ERRORLEVEL% EQU 0 (
        py "%SCRIPT_DIR%start_demo.py"
    ) else (
        python "%SCRIPT_DIR%start_demo.py"
    )
    popd
) else (
    echo start_demo.py not found.
)
pause
