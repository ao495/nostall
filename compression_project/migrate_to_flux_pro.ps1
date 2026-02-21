# === migrate_to_flux_pro.ps1 ===
# 旧 compression_project から必要ファイルだけを flux_pro にコピー
# 安全コピー＋ログ出力付き

$source = "C:\Users\kuron\Desktop\gemini_test\compression_project"
$target = "C:\Users\kuron\Desktop\gemini_test\compression_project\flux_pro"

# 移行対象ディレクトリとコピー先
$map = @{
    "compression_cli.py"       = "$target\core"
    "recovery_manager.py"      = "$target\core"
    "modes"                    = "$target\rules"
    "filters"                  = "$target\rules"
    "settings"                 = "$target\profiles"
    "analyze_rule_hits.py"     = "$target\reports"
    "analyze_zero_cases.py"    = "$target\reports"
    "benchmark.py"             = "$target\reports"
    "logs"                     = "$target\logs"
    "tests"                    = "$target\tests"
    "README_ja.md"             = "$target\docs"
    "LICENSE.txt"              = "$target\docs"
    "requirements.txt"         = "$target\docs"
}

# ログファイル作成
$logPath = "$target\migration_log.txt"
New-Item -ItemType File -Force -Path $logPath | Out-Null
"=== Flux Pro Migration Log ===" | Out-File -FilePath $logPath -Encoding UTF8

# === メイン処理 ===
foreach ($entry in $map.GetEnumerator()) {
    $srcPath = Join-Path $source $entry.Key
    $dstPath = $entry.Value

    if (Test-Path $srcPath) {

        # ディレクトリの場合
        if ((Get-Item $srcPath).PSIsContainer) {

            # 既にファイルがある場合は削除
            if ((Test-Path $dstPath) -and (-not (Get-Item $dstPath).PSIsContainer)) {
                Remove-Item $dstPath -Force
            }

            # フォルダ作成＋中身コピー
            New-Item -ItemType Directory -Force -Path $dstPath | Out-Null
            Copy-Item -Path (Join-Path $srcPath '*') -Destination $dstPath -Recurse -Force

        }
        # ファイルの場合
        else {
            $dstFolder = Split-Path $dstPath -Parent
            New-Item -ItemType Directory -Force -Path $dstFolder | Out-Null
            Copy-Item -Path $srcPath -Destination $dstPath -Force
        }

        $msg = "✅ Copied: $($entry.Key) → $dstPath"

    } else {
        $msg = "⚠️ Not found: $($entry.Key)"
    }

    Write-Host $msg
    $msg | Out-File -FilePath $logPath -Append -Encoding UTF8
}

Write-Host "`n📦 Migration complete! See log file:"
Write-Host $logPath
