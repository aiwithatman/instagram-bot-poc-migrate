# Schedule best reel performance check
# Run from an elevated PowerShell prompt (Admin):
#   powershell -ExecutionPolicy Bypass -File scripts\setup_best_reel_check.ps1

$ROOT = Split-Path -Path $PSScriptRoot -Parent
$PYTHON = Join-Path $ROOT ".venv\Scripts\python.exe"
$SCRIPT = Join-Path $ROOT "scripts\run_best_reel_check.py"
$TASK_NAME = "AnimeNewsDaily_BestReelCheck"

Write-Host "Creating: $TASK_NAME @ 10:00 daily"
schtasks /Create /F /TN $TASK_NAME /TR "`"$PYTHON`" `"$SCRIPT`"" /SC DAILY /ST 10:00 /IT /RL HIGHEST
if ($LASTEXITCODE -eq 0) {
    Write-Host "  OK"
    Write-Host "  Runs daily at 10:00 AM"
    Write-Host "  Checks best reel performance vs target (1000 views, 20 likes)"
    Write-Host "  Log: output\best_reel_check_log.txt"
} else {
    Write-Host "  FAILED (run as Admin)"
}
