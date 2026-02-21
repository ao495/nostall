# NoStall Navigation Hook インストールスクリプト
# ===============================================
# PowerShellプロファイルにNavigation Hookを自動インストール

param(
    [string]$CommanderUrl = "http://127.0.0.1:8200",
    [switch]$Force
)

$ErrorActionPreference = "Stop"

# プロファイルパスを取得
$profilePath = $PROFILE.CurrentUserAllHosts
$profileDir = Split-Path -Parent $profilePath

# プロファイルディレクトリが存在しない場合は作成
if (-not (Test-Path $profileDir)) {
    New-Item -ItemType Directory -Path $profileDir -Force | Out-Null
    Write-Host "[NoStall] Created profile directory: $profileDir" -ForegroundColor Green
}

# Hookスクリプトのパスを取得（このスクリプトと同じディレクトリ）
$hookScriptPath = Join-Path $PSScriptRoot "powershell_navigation_hook.ps1"

if (-not (Test-Path $hookScriptPath)) {
    Write-Host "[NoStall] ERROR: Hook script not found at: $hookScriptPath" -ForegroundColor Red
    exit 1
}

# プロファイルの内容を読み込み（存在する場合）
$profileContent = ""
if (Test-Path $profilePath) {
    $profileContent = Get-Content $profilePath -Raw -ErrorAction SilentlyContinue
    if ($null -eq $profileContent) {
        $profileContent = ""
    }
}

# 既にインストールされているかチェック
$hookMarker = "# NoStall Navigation Hook"
$alreadyInstalled = $profileContent -match [regex]::Escape($hookMarker)

if ($alreadyInstalled -and -not $Force) {
    Write-Host "[NoStall] Navigation hook is already installed in profile." -ForegroundColor Yellow
    Write-Host "[NoStall] Use -Force to reinstall." -ForegroundColor Yellow
    exit 0
}

# 既存のインストールを削除（Forceの場合）
if ($alreadyInstalled -and $Force) {
    Write-Host "[NoStall] Removing existing installation..." -ForegroundColor Yellow
    # Hookマーカーから次のマーカーまたはファイル終端までを削除
    $lines = $profileContent -split "`n"
    $newLines = @()
    $skipMode = $false
    
    foreach ($line in $lines) {
        if ($line -match [regex]::Escape($hookMarker)) {
            $skipMode = $true
            continue
        }
        if ($skipMode -and ($line -match "^# " -or $line.Trim() -eq "")) {
            # コメント行や空行はスキップ
            continue
        }
        if ($skipMode -and $line -match "^[^#]") {
            # Hookセクション終了（非コメント行が見つかった）
            $skipMode = $false
        }
        if (-not $skipMode) {
            $newLines += $line
        }
    }
    $profileContent = $newLines -join "`n"
}

# Hookスクリプトの内容を読み込み
$hookScriptContent = Get-Content $hookScriptPath -Raw

# Commander URLを設定する行を追加
$hookInstallBlock = @"

# ==========================================
# NoStall Navigation Hook
# ==========================================
# Installed: $(Get-Date -Format "yyyy-MM-dd HH:mm:ss")
# Hook script: $hookScriptPath

# Commander URLを設定
`$script:NoStallCommanderUrl = "$CommanderUrl"

# Hookスクリプトを読み込み
. "$hookScriptPath"

"@

# プロファイルに追加
$newProfileContent = $profileContent.TrimEnd() + "`n`n" + $hookInstallBlock

# プロファイルを保存
try {
    Set-Content -Path $profilePath -Value $newProfileContent -Encoding UTF8 -Force
    Write-Host "[NoStall] Navigation hook installed successfully!" -ForegroundColor Green
    Write-Host "[NoStall] Profile path: $profilePath" -ForegroundColor Gray
    Write-Host "[NoStall] Commander URL: $CommanderUrl" -ForegroundColor Gray
    Write-Host ""
    Write-Host "[NoStall] To activate, restart PowerShell or run:" -ForegroundColor Yellow
    Write-Host "  . `$PROFILE" -ForegroundColor Cyan
} catch {
    Write-Host "[NoStall] ERROR: Failed to write profile: $_" -ForegroundColor Red
    exit 1
}











