@echo off
REM NoStall Installer - ダブルクリック用ラッパー
REM 
REM このファイルをダブルクリックすると、install_nostall.ps1 が実行されます。

powershell -ExecutionPolicy Bypass -File "%~dp0install_nostall.ps1"

pause

