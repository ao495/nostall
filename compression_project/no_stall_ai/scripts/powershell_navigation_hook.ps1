# PowerShell Navigation Hook for LoggerMini
# PowerShell プロファイルに追加するか、手動で読み込む
# 使用方法: . .\scripts\powershell_navigation_hook.ps1

# LoggerMini のエンドポイント
$LoggerMiniUrl = "http://127.0.0.1:8200"

# 前回のディレクトリを記録
$script:LastDirectory = $PWD.Path

# cd コマンドをラップ
function Set-LocationWithLogging {
    param(
        [Parameter(Position=0)]
        [string]$Path = $null,
        
        [switch]$LiteralPath,
        [switch]$PassThru,
        [switch]$StackName
    )
    
    # 元のSet-Locationを実行
    if ($Path) {
        Set-Location -Path $Path -LiteralPath:$LiteralPath -PassThru:$PassThru -StackName:$StackName
    } else {
        Set-Location -Path $Path -LiteralPath:$LiteralPath -PassThru:$PassThru -StackName:$StackName
    }
    
    # ディレクトリが変化した場合、LoggerMiniに送信
    $currentDir = $PWD.Path
    if ($currentDir -ne $script:LastDirectory) {
        $logData = @{
            path = $currentDir
            reason = "cd"
            source = "powershell"
        } | ConvertTo-Json -Compress
        
        try {
            Invoke-RestMethod -Uri "$LoggerMiniUrl/logger/navigation" -Method Post -Body $logData -ContentType "application/json" -ErrorAction SilentlyContinue
        } catch {
            Write-Debug "Failed to send navigation log to LoggerMini: $_"
        }
        
        $script:LastDirectory = $currentDir
    }
}

# cd エイリアスを上書き
Set-Alias -Name cd -Value Set-LocationWithLogging -Force -Scope Global
Set-Alias -Name chdir -Value Set-LocationWithLogging -Force -Scope Global

# プロンプト関数でディレクトリ変化を検出（フォールバック）
function Prompt {
    $currentDir = $PWD.Path
    if ($currentDir -ne $script:LastDirectory) {
        $logData = @{
            path = $currentDir
            reason = "cd"
            source = "powershell"
        } | ConvertTo-Json -Compress
        
        try {
            Invoke-RestMethod -Uri "$LoggerMiniUrl/logger/navigation" -Method Post -Body $logData -ContentType "application/json" -ErrorAction SilentlyContinue
        } catch {
            # エラーは無視
        }
        
        $script:LastDirectory = $currentDir
    }
    
    # デフォルトのプロンプトを返す
    "PS $($executionContext.SessionState.Path.CurrentLocation)$('>' * ($nestedPromptLevel + 1)) "
}

Write-Host "[LoggerMini] Navigation hook installed" -ForegroundColor Green











