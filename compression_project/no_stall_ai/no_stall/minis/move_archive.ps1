# Archive script to move non-essential Mini folders
$archiveDir = "_archive_minis"
if (-not (Test-Path $archiveDir)) {
    New-Item -ItemType Directory -Path $archiveDir -Force | Out-Null
}

# Keep only these 14 Mini folders
$keepFolders = @(
    "clarify_mini",
    "fix_mini",
    "check_mini",
    "generate_mini",
    "github_mini",
    "port_watch_mini",
    "aggregator_mini",
    "error_detect_mini",
    "self_audit_mini",
    "reasoning_log_mini",
    "recovery_analyzer_mini",
    "rules_manager_mini",
    "network_watch_mini",
    "meta_autoheal_optimizer"
)

$moved = 0
Get-ChildItem -Directory | Where-Object {
    $_.Name -notin $keepFolders -and
    $_.Name -ne $archiveDir -and
    $_.Name -ne "__pycache__"
} | ForEach-Object {
    $target = Join-Path $archiveDir $_.Name
    Move-Item -Path $_.FullName -Destination $target -Force -ErrorAction SilentlyContinue
    if ($?) {
        $moved++
        Write-Host "Moved: $($_.Name)" -ForegroundColor Yellow
    }
}

Write-Host "`n[OK] Moved $moved folders to archive" -ForegroundColor Green
Write-Host "`nRemaining folders:" -ForegroundColor Cyan
Get-ChildItem -Directory | Where-Object { $_.Name -ne "_archive_minis" -and $_.Name -ne "__pycache__" } | ForEach-Object {
    Write-Host "  - $($_.Name)" -ForegroundColor Green
}




