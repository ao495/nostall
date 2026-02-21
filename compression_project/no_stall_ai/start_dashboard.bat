@echo off
echo ========================================
echo NoStall Loop Dashboard を起動します
echo ========================================
cd /d "%~dp0"
streamlit run loop_dashboard.py
pause




