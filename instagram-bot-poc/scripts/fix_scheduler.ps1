# Fix Task Scheduler — run as Administrator
# 1. Change all 8 tasks from "Interactive only" → "Run whether logged on or not"
# 2. Create a startup/logon catchup task
#
# Usage:
#   Right-click → "Run with PowerShell" as Administrator
#   OR: powershell -ExecutionPolicy Bypass -File scripts\fix_scheduler.ps1

$ErrorActionPreference = "Continue"
$USER = [Environment]::UserName
$PROJECT_DIR = "C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc"
$PYTHON = "$PROJECT_DIR\.venv\Scripts\python.exe"

$TASKS = @(
    @{Name="AnimeNewsDailyBatch_morning";    Slot="morning"}
    @{Name="AnimeNewsDailyBatch_afternoon";  Slot="afternoon"}
    @{Name="AnimeNewsDailyBatch_evening";    Slot="evening"}
    @{Name="AnimeNewsDailyBatch_late";       Slot="late"}
    @{Name="InstagramBot-morning";           Slot="morning"}
    @{Name="InstagramBot-afternoon";         Slot="afternoon"}
    @{Name="InstagramBot-evening";           Slot="evening"}
    @{Name="InstagramBot-late";              Slot="late"}
)

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  FIXING TASK SCHEDULER" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# ── STEP 1: Change logon mode for all 8 tasks ──
Write-Host "STEP 1: Changing tasks to 'Run whether logged on or not'" -ForegroundColor Yellow
Write-Host "You will be prompted for your Windows password once per task."
Write-Host ""

foreach ($t in $TASKS) {
    $name = $t.Name
    Write-Host "  Fixing: $name" -ForegroundColor White
    try {
        schtasks /change /tn "\$name" /RU "$USER" 2>&1
        Write-Host "    OK" -ForegroundColor Green
    } catch {
        Write-Host "    FAILED: $_" -ForegroundColor Red
    }
}

# ── STEP 2: Create startup catchup task ──
Write-Host ""
Write-Host "STEP 2: Creating startup catchup task" -ForegroundColor Yellow

$CATCHUP_NAME = "AnimeNewsDailyBatch_catchup"
$CATCHUP_ACTION = New-ScheduledTaskAction -Execute "$PYTHON" -Argument "$PROJECT_DIR\scripts\run_startup.py"
$CATCHUP_TRIGGER = New-ScheduledTaskTrigger -AtLogOn -User "$USER"
$CATCHUP_SETTINGS = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
$CATCHUP_PRINCIPAL = New-ScheduledTaskPrincipal -UserId "$USER" -RunLevel Limited -LogonType Interactive

try {
    Register-ScheduledTask -TaskName "$CATCHUP_NAME" `
        -Action $CATCHUP_ACTION `
        -Trigger $CATCHUP_TRIGGER `
        -Settings $CATCHUP_SETTINGS `
        -Principal $CATCHUP_PRINCIPAL `
        -Force
    Write-Host "  Created: $CATCHUP_NAME (runs at user logon)" -ForegroundColor Green
} catch {
    Write-Host "  FAILED to create catchup task: $_" -ForegroundColor Red
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  DONE" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "What was changed:" -ForegroundColor White
Write-Host "  1. All 8 existing tasks → run when PC is locked" -ForegroundColor Green
Write-Host "  2. New 'AnimeNewsDailyBatch_catchup' task → runs at logon" -ForegroundColor Green
Write-Host "     (catches up missed slots after reboot)" -ForegroundColor Green
Write-Host ""
Write-Host "Verify: schtasks /Query /FO LIST /V /TN `"\AnimeNewsDailyBatch_morning`"" -ForegroundColor Gray
Write-Host "  Logon Mode should say: 'Run whether user is logged on or not'" -ForegroundColor Gray
