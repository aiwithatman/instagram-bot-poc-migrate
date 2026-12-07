# Makes the remaining scheduled tasks launch without console windows.
# Run once in an ELEVATED PowerShell (right-click PowerShell -> Run as administrator):
#     powershell -ExecutionPolicy Bypass -File scripts\quiet_tasks.ps1
#
# Why: these tasks run the venv python.exe shim, which allocates a visible
# console window while the task runs (e.g. the gaming batch at 22:00).
# Switching them to pythonw.exe + the venv sitecustomize.py keeps every
# child process (ffmpeg, yt-dlp, ...) window-less too.

$root = "C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc"
$pw   = "$root\.venv\Scripts\pythonw.exe"

schtasks /change /tn "AnimeNewsDaily_BestReelCheck" /tr "$pw $root\scripts\run_best_reel_check.py"
schtasks /change /tn "AnimeNewsDailyGaming"         /tr "$pw $root\scripts\run_night_gaming.py"
schtasks /change /tn "AnimeNewsDailyBatch_evening"  /tr "$pw $root\scripts\run_daily_batch.py evening"

# Legacy auto-reply task is broken (0x80070002) and superseded by AnimeNewsAutoReply2.
schtasks /change /tn "AnimeNewsAutoReply" /disable

Write-Host ""
Write-Host "Task To Run now:"
foreach ($n in "AnimeNewsDaily_BestReelCheck","AnimeNewsDailyGaming","AnimeNewsDailyBatch_evening") {
    $line = (schtasks /query /fo csv /v /tn $n | Select-Object -Skip 1) -split '","'
    Write-Host ("  {0} -> {1}" -f $n, $line[8])
}
