# NoStall Navigation Hook for PowerShell
# ======================================
# PowerShellプロファイルに自動インストールされるフック
# $PWD変更を検知してCommanderの/logger/navigationエンドポイントへ送信

# Commander API URL（デフォルト）
$script:NoStallCommanderUrl = "http://127.0.0.1:8200"
$script:LastLoggedPath = $null
$script:NavigationHookEnabled = $true

# Commander URLを設定する関数
function Set-NoStallCommanderUrl {
    param([string]$Url)
    $script:NoStallCommanderUrl = $Url
    Write-Host "[NoStall] Commander URL set to: $Url" -ForegroundColor Green
}

# Navigation Hookを有効/無効化
function Enable-NoStallNavigationHook {
    $script:NavigationHookEnabled = $true
    Write-Host "[NoStall] Navigation hook enabled" -ForegroundColor Green
}

function Disable-NoStallNavigationHook {
    $script:NavigationHookEnabled = $false
    Write-Host "[NoStall] Navigation hook disabled" -ForegroundColor Yellow
}

# Navigationログを送信する関数
function Send-NavigationLog {
    param(
        [string]$Path,
        [string]$Reason = "cd",
        [string]$Source = "powershell_hook"
    )
    
    if (-not $script:NavigationHookEnabled) {
        return
    }
    
    # 同じパスを連続で送信しない（重複防止）
    if ($script:LastLoggedPath -eq $Path) {
        return
    }
    
    try {
        $body = @{
            path = $Path
            reason = $Reason
            source = $Source
        } | ConvertTo-Json
        
        $response = Invoke-RestMethod -Uri "$script:NoStallCommanderUrl/logger/navigation" `
            -Method Post `
            -Body $body `
            -ContentType "application/json; charset=utf-8" `
            -ErrorAction SilentlyContinue `
            -TimeoutSec 1
        
        $script:LastLoggedPath = $Path
    } catch {
        # エラーは無視（Commanderが起動していない場合など）
        # Write-Host "[NoStall] Failed to send navigation log: $_" -ForegroundColor DarkGray
    }
}

# PowerShellのPrompt関数をオーバーライドしてフックを追加
function NoStall-Prompt {
    # 現在のパスを取得
    $currentPath = (Get-Location).Path
    
    # パスが変更された場合のみログを送信
    if ($script:LastLoggedPath -ne $currentPath) {
        Send-NavigationLog -Path $currentPath -Reason "cd" -Source "powershell_hook"
    }
    
    # 元のPrompt関数を呼び出し（存在する場合）
    if (Get-Command -Name "Prompt" -ErrorAction SilentlyContinue) {
        # 元のPrompt関数が存在する場合はそれを呼び出す
        # ただし、無限ループを避けるため、一時的に無効化
        $originalPrompt = Get-Command Prompt -ErrorAction SilentlyContinue
        if ($originalPrompt) {
            # 元の関数を実行（再帰を避ける）
            $script:NoStallPromptCalling = $true
            try {
                & $originalPrompt.ScriptBlock
            } finally {
                $script:NoStallPromptCalling = $false
            }
        } else {
            # デフォルトのプロンプト
            "PS $($currentPath)> "
        }
    } else {
        # デフォルトのプロンプト
        "PS $($currentPath)> "
    }
}

# Set-Location関数をラップしてフックを追加
function NoStall-SetLocation {
    param(
        [Parameter(ValueFromPipeline=$true, ValueFromPipelineByPropertyName=$true)]
        [string[]]$Path,
        [switch]$LiteralPath,
        [switch]$PassThru
    )
    
    # 元のSet-Locationを呼び出し
    if ($LiteralPath) {
        Set-Location -LiteralPath $Path -PassThru:$PassThru
    } else {
        Set-Location -Path $Path -PassThru:$PassThru
    }
    
    # パス変更をログに記録
    $newPath = (Get-Location).Path
    Send-NavigationLog -Path $newPath -Reason "cd" -Source "powershell_hook"
}

# Set-Locationのエイリアスを上書き（cd, chdir, sl）
# 注意: 既存のエイリアスを削除してから新しい関数を設定
Remove-Item alias:cd -ErrorAction SilentlyContinue
Remove-Item alias:chdir -ErrorAction SilentlyContinue
Remove-Item alias:sl -ErrorAction SilentlyContinue

# 新しいエイリアスを設定
Set-Alias -Name cd -Value NoStall-SetLocation -Scope Global
Set-Alias -Name chdir -Value NoStall-SetLocation -Scope Global
Set-Alias -Name sl -Value NoStall-SetLocation -Scope Global

# 初期化: 現在のパスをログに記録
$script:LastLoggedPath = (Get-Location).Path
Send-NavigationLog -Path $script:LastLoggedPath -Reason "init" -Source "powershell_hook"

Write-Host "[NoStall] Navigation hook installed successfully" -ForegroundColor Green
Write-Host "[NoStall] Commander URL: $script:NoStallCommanderUrl" -ForegroundColor Gray











