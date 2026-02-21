# PowerShell Hooks インストールスクリプト
# LoggerMini の PowerShell フックをプロファイルに追加します

$ErrorActionPreference = "Stop"

# プロファイルパスを取得
$profilePath = $PROFILE.CurrentUserAllHosts

# スクリプトディレクトリを取得
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir

# フックスクリプトのパス
$errorHookPath = Join-Path $scriptDir "powershell_error_hook.ps1"
$navHookPath = Join-Path $scriptDir "powershell_navigation_hook.ps1"

# プロファイルが存在しない場合は作成
if (-not (Test-Path $profilePath)) {
    $profileDir = Split-Path -Parent $profilePath
    if (-not (Test-Path $profileDir)) {
        New-Item -ItemType Directory -Path $profileDir -Force | Out-Null
    }
    New-Item -ItemType File -Path $profilePath -Force | Out-Null
}

# プロファイルの内容を読み込み
$profileContent = Get-Content $profilePath -Raw -ErrorAction SilentlyContinue

# インストールマーカー
$marker = "# NoStall LoggerMini Hooks (installed by install_powershell_hooks.ps1)"

# 既にインストールされているかチェック
if ($profileContent -and $profileContent.Contains($marker)) {
    Write-Host "[INFO] PowerShell hooks are already installed in profile" -ForegroundColor Yellow
    Write-Host "Profile path: $profilePath" -ForegroundColor Cyan
    exit 0
}

# フックスクリプトの内容を追加
$hookContent = @"

$marker
# Error Hook
. "$errorHookPath"

# Navigation Hook
. "$navHookPath"

"@

# プロファイルに追加
Add-Content -Path $profilePath -Value $hookContent -Encoding UTF8

Write-Host "[OK] PowerShell hooks installed successfully!" -ForegroundColor Green
Write-Host "Profile path: $profilePath" -ForegroundColor Cyan
Write-Host ""
Write-Host "To activate the hooks, please:" -ForegroundColor Yellow
Write-Host "  1. Restart PowerShell, or" -ForegroundColor Yellow
Write-Host "  2. Run: . `$PROFILE" -ForegroundColor Yellow











