# Create a Task Scheduler trigger for auto_reply every 15 min
# Run from an elevated PowerShell prompt (Admin):
#   powershell -ExecutionPolicy Bypass -File scripts\setup_auto_reply_scheduler.ps1

$ROOT = Split-Path -Path $PSScriptRoot -Parent
$PYTHON = Join-Path $ROOT ".venv\Scripts\python.exe"
$SCRIPT = Join-Path $ROOT "scripts\auto_reply.py"
$TASK_NAME = "AnimeNewsAutoReply"
$TASK = "${TASK_NAME}_15min"

$TR = "`"$PYTHON`" `"$SCRIPT`""
Write-Host "Creating: $TASK (every 15 min, daily 06:00-23:59)"
schtasks /Create /F /TN $TASK /TR $TR /SC MINUTE /MO 15 /SD 01/01/2025 /ST 06:00 /ET 23:59 /K /IT /RL HIGHEST
if ($LASTEXITCODE -eq 0) {
    Write-Host "  OK"
} else {
    Write-Host "  FAILED (run as Admin)"
}

Write-Host "`nDone. Verify with: schtasks /Query /TN AnimeNewsAutoReply_*"
