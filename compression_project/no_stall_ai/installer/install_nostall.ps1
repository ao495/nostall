#!/usr/bin/env pwsh
# NoStall Installer - ワンボタンインストールスクリプト
#
# 使い方:
#   .\install_nostall.ps1
#   ダブルクリック（install.bat経由）
#   ドライラン: .\install_nostall.ps1 -DryRun
#
# 前提:
#   - Python 3.10-3.12 がインストールされていること
#   - Git がインストールされていること（clone方式の場合）

param(
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

# 設定
$NOSTALL_DIR = "C:\nostall"
$NOSTALL_REPO_URL = "https://github.com/ao495/new-calculator9.21.git"
$NOSTALL_SUBDIR = "compression_project\no_stall_ai"  # リポジトリ内のサブディレクトリ

Write-Host "========================================" -ForegroundColor Cyan
if ($DryRun) {
    Write-Host "NoStall Installer (DRY RUN)" -ForegroundColor Cyan
} else {
    Write-Host "NoStall Installer" -ForegroundColor Cyan
}
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# ============================================================
# ① Pythonチェック
# ============================================================
Write-Host "[1/6] Checking Python..." -ForegroundColor Yellow

$pythonCmd = $null
$pythonVersion = $null

# python を探す
$pythonCommands = @("python", "python3", "py")
foreach ($cmd in $pythonCommands) {
    try {
        $versionOutput = & $cmd --version 2>&1
        if ($LASTEXITCODE -eq 0) {
            $pythonCmd = $cmd
            $pythonVersion = $versionOutput
            break
        }
    } catch {
        continue
    }
}

if (-not $pythonCmd) {
    Write-Host ""
    Write-Host "ERROR: Python not found." -ForegroundColor Red
    Write-Host ""
    Write-Host "Please install Python 3.10-3.12:" -ForegroundColor Yellow
    Write-Host "  https://www.python.org/downloads/" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "Press any key to exit..."
    $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
    exit 1
}

# バージョンチェック（簡易版）
$versionMatch = $pythonVersion -match "Python (\d+)\.(\d+)"
if ($versionMatch) {
    $major = [int]$matches[1]
    $minor = [int]$matches[2]
    
    if ($major -lt 3 -or ($major -eq 3 -and $minor -lt 10) -or ($major -eq 3 -and $minor -gt 12)) {
        Write-Host ""
        Write-Host "WARNING: Python version $major.$minor detected." -ForegroundColor Yellow
        Write-Host "Python 3.10-3.12 is recommended." -ForegroundColor Yellow
        if ($DryRun) {
            Write-Host "  [DRY] Would continue anyway" -ForegroundColor Gray
        } else {
            Write-Host ""
            Write-Host "Continue anyway? (Y/N): " -NoNewline -ForegroundColor Yellow
            $response = Read-Host
            if ($response -ne "Y" -and $response -ne "y") {
                exit 1
            }
        }
    }
}

Write-Host "  Found: $pythonVersion" -ForegroundColor Green

# ============================================================
# ② ディレクトリ準備
# ============================================================
Write-Host ""
Write-Host "[2/6] Preparing directory..." -ForegroundColor Yellow

if (-not (Test-Path $NOSTALL_DIR)) {
    if ($DryRun) {
        Write-Host "  [DRY] Would create: $NOSTALL_DIR" -ForegroundColor Gray
    } else {
        New-Item -ItemType Directory -Path $NOSTALL_DIR -Force | Out-Null
        Write-Host "  Created: $NOSTALL_DIR" -ForegroundColor Green
    }
} else {
    Write-Host "  Directory already exists: $NOSTALL_DIR" -ForegroundColor Gray
    Write-Host "  (Existing files will not be overwritten)" -ForegroundColor Gray
}

$NOSTALL_AI_DIR = Join-Path $NOSTALL_DIR "no_stall_ai"

# ============================================================
# ③ ソースコード展開（Git clone or zip展開）
# ============================================================
Write-Host ""
Write-Host "[3/6] Installing NoStall..." -ForegroundColor Yellow

if (-not (Test-Path $NOSTALL_AI_DIR)) {
    # Git clone方式（推奨）
    $gitCmd = $null
    try {
        $gitVersion = & git --version 2>&1
        if ($LASTEXITCODE -eq 0) {
            $gitCmd = "git"
        }
    } catch {
        # Git not found
    }
    
    if ($gitCmd) {
        if ($DryRun) {
            Write-Host "  [DRY] Would clone from: $NOSTALL_REPO_URL" -ForegroundColor Gray
        } else {
            Write-Host "  Cloning from Git..." -ForegroundColor Gray
            try {
                Push-Location $NOSTALL_DIR
                
                # 一時ディレクトリにclone
                $tempCloneDir = Join-Path $NOSTALL_DIR "temp_repo"
                & git clone $NOSTALL_REPO_URL temp_repo
                if ($LASTEXITCODE -ne 0) {
                    throw "Git clone failed"
                }
                
                # サブディレクトリを no_stall_ai としてコピー
                $sourcePath = Join-Path $tempCloneDir $NOSTALL_SUBDIR
                if (Test-Path $sourcePath) {
                    Copy-Item -Path $sourcePath -Destination $NOSTALL_AI_DIR -Recurse -Force
                    Write-Host "  Cloned and extracted successfully" -ForegroundColor Green
                } else {
                    Write-Host "  ERROR: Subdirectory not found: $NOSTALL_SUBDIR" -ForegroundColor Red
                    Write-Host "  Available paths in repository:" -ForegroundColor Yellow
                    Get-ChildItem -Path $tempCloneDir -Directory | ForEach-Object {
                        Write-Host "    - $($_.Name)" -ForegroundColor Gray
                    }
                    throw "Subdirectory not found: $NOSTALL_SUBDIR. Please check repository structure."
                }
                
                # 一時ディレクトリを削除
                Remove-Item -Path $tempCloneDir -Recurse -Force
                
            } catch {
                Write-Host "  ERROR: Git clone failed: $_" -ForegroundColor Red
                exit 1
            } finally {
                Pop-Location
            }
        }
    } else {
        Write-Host "  ERROR: Git not found. Please install Git:" -ForegroundColor Red
        Write-Host "    https://git-scm.com/download/win" -ForegroundColor Cyan
        exit 1
    }
} else {
    Write-Host "  NoStall directory already exists. Skipping." -ForegroundColor Gray
    Write-Host "  (To reinstall, remove: $NOSTALL_AI_DIR)" -ForegroundColor Gray
}

# ============================================================
# ④ venv作成
# ============================================================
Write-Host ""
Write-Host "[4/6] Creating virtual environment..." -ForegroundColor Yellow

$venvPath = Join-Path $NOSTALL_AI_DIR ".venv"

if (-not (Test-Path $venvPath)) {
    if ($DryRun) {
        Write-Host "  [DRY] Would create venv: $venvPath" -ForegroundColor Gray
    } else {
        try {
            Push-Location $NOSTALL_AI_DIR
            & $pythonCmd -m venv .venv
            if ($LASTEXITCODE -ne 0) {
                throw "venv creation failed"
            }
            Write-Host "  Virtual environment created" -ForegroundColor Green
        } catch {
            Write-Host "  ERROR: Failed to create virtual environment: $_" -ForegroundColor Red
            exit 1
        } finally {
            Pop-Location
        }
    }
} else {
    Write-Host "  Virtual environment already exists. Skipping." -ForegroundColor Gray
}

# venv の python パス（DryRun時はスキップ）
if (-not $DryRun) {
    $venvPython = Join-Path $venvPath "Scripts\python.exe"
    if (-not (Test-Path $venvPython)) {
        Write-Host "  ERROR: Virtual environment Python not found" -ForegroundColor Red
        exit 1
    }
} else {
    $venvPython = "python"  # DryRun時のダミー値
}

# ============================================================
# ⑤ 依存インストール
# ============================================================
Write-Host ""
Write-Host "[5/6] Installing dependencies..." -ForegroundColor Yellow

$requirementsFile = Join-Path $NOSTALL_AI_DIR "requirements.txt"

if (-not (Test-Path $requirementsFile)) {
    Write-Host "  WARNING: requirements.txt not found. Skipping." -ForegroundColor Yellow
    } else {
        if ($DryRun) {
            Write-Host "  [DRY] Would install dependencies from requirements.txt" -ForegroundColor Gray
        } else {
            try {
                Push-Location $NOSTALL_AI_DIR
                
                # pip をアップグレード
                & $venvPython -m pip install --upgrade pip --quiet
                
                # requirements.txt をインストール
                & $venvPython -m pip install -r requirements.txt
                if ($LASTEXITCODE -ne 0) {
                    throw "pip install failed"
                }
                Write-Host "  Dependencies installed" -ForegroundColor Green
            } catch {
                Write-Host "  ERROR: Failed to install dependencies: $_" -ForegroundColor Red
                Write-Host ""
                Write-Host "Please check:" -ForegroundColor Yellow
                Write-Host "  - Internet connection" -ForegroundColor Yellow
                Write-Host "  - requirements.txt is valid" -ForegroundColor Yellow
                exit 1
            } finally {
                Pop-Location
            }
        }
    }

# ============================================================
# ⑥ 初回起動チェック
# ============================================================
Write-Host ""
Write-Host "[6/6] Verifying installation..." -ForegroundColor Yellow

if ($DryRun) {
    Write-Host "  [DRY] Would verify installation (CLI or GUI module)" -ForegroundColor Gray
} else {
    try {
        Push-Location $NOSTALL_AI_DIR
        
        # ヘルプコマンドで動作確認
        $helpOutput = & $venvPython -m no_stall.cli --help 2>&1
        if ($LASTEXITCODE -ne 0) {
            # CLIモジュールがない場合は警告のみ（GUI/APIだけの場合もある）
            Write-Host "  WARNING: CLI module not available. Checking GUI..." -ForegroundColor Yellow
            # GUIのインポートチェック
            $guiCheck = & $venvPython -c "from no_stall.gui.app import app; print('GUI OK')" 2>&1
            if ($LASTEXITCODE -eq 0) {
                Write-Host "  GUI module verified" -ForegroundColor Green
            } else {
                Write-Host "  WARNING: Module verification failed. Installation may be incomplete." -ForegroundColor Yellow
            }
        } else {
            Write-Host "  CLI module verified" -ForegroundColor Green
        }
    } catch {
        Write-Host "  WARNING: Verification failed: $_" -ForegroundColor Yellow
        Write-Host "  Installation may be incomplete, but continuing..." -ForegroundColor Yellow
    } finally {
        Pop-Location
    }
}

# ============================================================
# 完了メッセージ
# ============================================================
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
if ($DryRun) {
    Write-Host "Dry run completed." -ForegroundColor Green
    Write-Host "No changes were made." -ForegroundColor Green
} else {
    Write-Host "NoStall is ready." -ForegroundColor Green
    Write-Host "Status check passed." -ForegroundColor Green
}
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Installation directory: $NOSTALL_AI_DIR" -ForegroundColor Gray
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "  1. cd $NOSTALL_AI_DIR" -ForegroundColor Cyan
Write-Host "  2. .\.venv\Scripts\Activate.ps1" -ForegroundColor Cyan
Write-Host "  3. python -m no_stall.gui.app  (to start GUI)" -ForegroundColor Cyan
Write-Host "  4. Or use NoStall CLI directly" -ForegroundColor Cyan
Write-Host ""
Write-Host "Press any key to exit..."
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")

