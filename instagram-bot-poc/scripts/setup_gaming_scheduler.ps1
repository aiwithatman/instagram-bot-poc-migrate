# Schedule the gaming batch to run nightly at 10 PM
# Run from an elevated PowerShell prompt (Admin):
#   powershell -ExecutionPolicy Bypass -File scripts\setup_gaming_scheduler.ps1

$ROOT = Split-Path -Path $PSScriptRoot -Parent
$PYTHON = Join-Path $ROOT ".venv\Scripts\python.exe"
$SCRIPT = Join-Path $ROOT "scripts\run_night_gaming.py"
$TASK_NAME = "AnimeNewsDailyGaming"

$tr = "`"$PYTHON`" `"$SCRIPT`""
Write-Host "Creating: $TASK_NAME @ 22:00"
schtasks /Create /F /TN $TASK_NAME /TR $tr /SC DAILY /ST 22:00 /IT /RL HIGHEST
if ($LASTEXITCODE -eq 0) {
    Write-Host "  OK"
} else {
    Write-Host "  FAILED (run as Admin)"
    exit 1
}

Write-Host "`nDone. Verify with: schtasks /Query /TN $TASK_NAME"
