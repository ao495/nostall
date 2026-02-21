# PowerShell Error Hook for LoggerMini
# PowerShell プロファイルに追加するか、手動で読み込む
# 使用方法: . .\scripts\powershell_error_hook.ps1

# LoggerMini のエンドポイント（HTTP API経由で送信する想定）
$LoggerMiniUrl = "http://127.0.0.1:8200"

# エラーハンドラーを設定
$ErrorActionPreference = "Continue"

# エラー発生時のフック
$ErrorHandler = {
    param($ErrorRecord)
    
    $errorInfo = @{
        message = $ErrorRecord.Exception.Message
        category = $ErrorRecord.CategoryInfo.Category
        target = $ErrorRecord.TargetObject
        script = $ErrorRecord.InvocationInfo.ScriptName
        line = $ErrorRecord.InvocationInfo.ScriptLineNumber
        command = $ErrorRecord.InvocationInfo.Line
        cwd = (Get-Location).Path
        timestamp = (Get-Date).ToUniversalTime().ToString("o")
    }
    
    # LoggerMini に送信（HTTP POST）
    try {
        $body = @{
            message = $errorInfo.message
            context = @{
                category = $errorInfo.category
                target = $errorInfo.target
                script = $errorInfo.script
                line = $errorInfo.line
                command = $errorInfo.command
            }
            source = "powershell"
        } | ConvertTo-Json -Compress
        
        Invoke-RestMethod -Uri "$LoggerMiniUrl/logger/error" -Method Post -Body $body -ContentType "application/json" -ErrorAction SilentlyContinue
    } catch {
        # LoggerMini が利用できない場合は無視（エラーを無限ループさせない）
        Write-Debug "Failed to send error to LoggerMini: $_"
    }
}

# エラーイベントにハンドラーを登録
Register-EngineEvent -SourceIdentifier PowerShell.Exiting -Action $ErrorHandler

# コマンド実行時のエラーも捕捉
function Invoke-CommandWithLogging {
    param(
        [string]$Command,
        [string]$Cwd = (Get-Location).Path
    )
    
    try {
        Push-Location $Cwd
        $output = Invoke-Expression $Command
        $exitCode = $LASTEXITCODE
        if ($exitCode -eq $null) { $exitCode = 0 }
        
        # 成功ログ（LoggerMini に送信）
        $logData = @{
            command = $Command
            cwd = $Cwd
            exit_code = $exitCode
            timestamp = (Get-Date).ToUniversalTime().ToString("o")
        }
        
        try {
            $body = @{
                command = $logData.command
                cwd = $logData.cwd
                exit_code = $logData.exit_code
                shell = "powershell"
            } | ConvertTo-Json -Compress
            
            Invoke-RestMethod -Uri "$LoggerMiniUrl/logger/command" -Method Post -Body $body -ContentType "application/json" -ErrorAction SilentlyContinue
        } catch {
            Write-Debug "Failed to send command log to LoggerMini: $_"
        }
        
        return $output
    } catch {
        # エラーログ
        $ErrorHandler.Invoke($_)
        throw
    } finally {
        Pop-Location
    }
}

# エクスポート
Export-ModuleMember -Function Invoke-CommandWithLogging

