# PowerShell起動スクリプト: NoStall & Mini GUI Manager
# Streamlitベースの統合管理GUI

# UTF-8 環境に統一（文字化け対策）
$env:PYTHONIOENCODING = "utf-8"
chcp 65001 | Out-Null

Write-Host "============================================================"
Write-Host "Starting NoStall & Mini Services GUI Manager"
Write-Host "============================================================"
Write-Host ""

# StreamlitでGUIを起動
streamlit run nostall_mini_gui.py --server.port 8501 --server.address 127.0.0.1












