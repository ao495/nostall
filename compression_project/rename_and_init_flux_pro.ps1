# === rename_and_init_flux_pro.ps1 ===
# flux_pro 内の初期セットアップ（改名・config作成・mode登録）

$base = "C:\Users\kuron\Desktop\gemini_test\compression_project\flux_pro"

# ---- 1. core のリネーム ----
$oldCore = "$base\core\compression_cli.py"
$newCore = "$base\core\compression_core.py"
if (Test-Path $oldCore) {
    Rename-Item -Path $oldCore -NewName "compression_core.py" -Force
    Write-Host "✅ Renamed: compression_cli.py → compression_core.py"
}

# ---- 2. profiles/config_base.yml ----
$profileDir = "$base\profiles"
New-Item -ItemType Directory -Force -Path $profileDir | Out-Null
$configPath = "$profileDir\config_base.yml"

$configContent = @"
# === Flux Pro Base Configuration ===
mode: auto        # auto / human / ai / hybrid / extreme
compression:
  level: balanced
  retry_limit: 3
  safe_mode: true
paths:
  input: ../../inputs/
  output: ../../outputs/
  logs: ../../logs/
logging:
  enable: true
  format: jsonl
"@

Set-Content -Path $configPath -Value $configContent -Encoding UTF8
Write-Host "✅ Created: profiles/config_base.yml"

# ---- 3. モード登録ファイル ----
$modesPath = "$base\rules\mode_registry.json"
$modes = Get-ChildItem "$base\rules" -Filter "*.py" | Where-Object { $_.Name -notmatch "rules_" } | Select-Object -ExpandProperty Name
$modes | ConvertTo-Json -Depth 2 | Out-File $modesPath -Encoding UTF8
Write-Host "✅ Mode registry generated: rules/mode_registry.json"

Write-Host "`n🎯 Flux Pro initialization complete."
