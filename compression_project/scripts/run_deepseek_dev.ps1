# PowerShell起動スクリプト: DeepSeek開発アシスタント
# Streamlitベースの開発統合GUI

# UTF-8 環境に統一（文字化け対策）
$env:PYTHONIOENCODING = "utf-8"
chcp 65001 | Out-Null

Write-Host "============================================================"
Write-Host "Starting DeepSeek Development Assistant"
Write-Host "============================================================"
Write-Host ""

# StreamlitでGUIを起動
streamlit run deepseek_dev_integration.py --server.port 8502 --server.address 127.0.0.1












