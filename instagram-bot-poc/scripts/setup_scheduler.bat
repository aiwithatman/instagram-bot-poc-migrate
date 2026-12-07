@echo off
echo ============================================
echo  AnimeNewsDaily — 4x Daily Scheduler Setup
echo ============================================
echo.
echo This script creates 4 daily Task Scheduler triggers.
echo It MUST run as Administrator.
echo.
echo If UAC pops up, click YES.
echo.
pause

cd /d "%~dp0.."

set PYTHON="%CD%\.venv\Scripts\python.exe"
set SCRIPT="%CD%\scripts\run_daily_batch.py"
set TASK_NAME=AnimeNewsDailyBatch

schtasks /Create /F /TN %TASK_NAME%_morning   /TR "%PYTHON% %SCRIPT% morning"   /SC DAILY /ST 08:00 /IT /RL HIGHEST
schtasks /Create /F /TN %TASK_NAME%_afternoon  /TR "%PYTHON% %SCRIPT% afternoon"  /SC DAILY /ST 12:00 /IT /RL HIGHEST
schtasks /Create /F /TN %TASK_NAME%_evening    /TR "%PYTHON% %SCRIPT% evening"    /SC DAILY /ST 17:00 /IT /RL HIGHEST
schtasks /Create /F /TN %TASK_NAME%_late       /TR "%PYTHON% %SCRIPT% late"       /SC DAILY /ST 21:00 /IT /RL HIGHEST

echo.
echo Done. Verify with:
echo   schtasks /Query /TN AnimeNewsDailyBatch_*
pause
