# run_plots.ps1

# 今日の日付を取得
$today = (python -c "import datetime; print(datetime.date.today())").Trim()
Write-Host "Today's date: $today"

# レポートディレクトリ
$reportDir = "bench/reports/$today"

# ディレクトリ作成＆存在確認
if (-not (Test-Path $reportDir)) {
    New-Item -ItemType Directory -Path $reportDir -Force | Out-Null
    if (-not (Test-Path $reportDir)) {
        Write-Host "Failed to create report directory: $reportDir" -ForegroundColor Red
        exit 1
    }
}

Write-Host "Report directory: $reportDir"

# グラフ生成
python bench/generate_plots.py --date $today --output $reportDir
$pythonExitCode = $LASTEXITCODE # Pythonスクリプトの終了コードを取得

if ($pythonExitCode -ne 0) {
    Write-Host "Error: Python script failed with exit code $pythonExitCode" -ForegroundColor Red
    exit 1 # スクリプトをエラー終了
}

# 画像コピー
$sourcePlotsDir = "bench/plots"
$destinationPlotsDir = "$reportDir/plots"
if (-not (Test-Path $destinationPlotsDir)) {
    New-Item -ItemType Directory -Path $destinationPlotsDir -Force | Out-Null
}
Get-ChildItem -Path "$sourcePlotsDir/*.png" -File | ForEach-Object {
    Copy-Item -Path $_.FullName -Destination $destinationPlotsDir -Force
}

# Markdownファイルをコピー
$sourceMdFile = "bench/bench_summary_report_$today.md"
if (Test-Path $sourceMdFile) {
    Copy-Item -Path $sourceMdFile -Destination $reportDir -Force
}

Write-Host "Generated files copied to $reportDir"

# 出力確認（自動で開かない）
Write-Host "Report generated at: $reportDir" -ForegroundColor Green