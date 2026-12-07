# Create 4 Windows Task Scheduler triggers
# Run from an elevated PowerShell prompt (Admin):
#   powershell -ExecutionPolicy Bypass -File scripts\setup_scheduler.ps1

$ROOT = Split-Path -Path $PSScriptRoot -Parent
$PYTHON = Join-Path $ROOT ".venv\Scripts\python.exe"
$SCRIPT = Join-Path $ROOT "scripts\run_daily_batch.py"
$TASK_NAME = "AnimeNewsDailyBatch"

$SLOTS = @(
    @{slot="morning";   time="08:00"}
    @{slot="afternoon"; time="12:00"}
    @{slot="evening";   time="17:00"}
    @{slot="late";      time="21:00"}
)

foreach ($s in $SLOTS) {
    $task = "${TASK_NAME}_$($s.slot)"
    $tr = "`"$PYTHON`" `"$SCRIPT`" $($s.slot)"
    Write-Host "Creating: $task @ $($s.time)"
    schtasks /Create /F /TN $task /TR $tr /SC DAILY /ST $s.time /IT /RL HIGHEST
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  OK"
    } else {
        Write-Host "  FAILED (run as Admin)"
    }
}

Write-Host "`nDone. Verify with: schtasks /Query /TN AnimeNewsDailyBatch_*"
