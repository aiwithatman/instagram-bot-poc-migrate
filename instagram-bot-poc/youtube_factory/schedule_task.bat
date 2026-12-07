@echo off
REM Schedule the FactWizard daily runner: 2 videos/day (1 history + 1 animal).
REM Runs every day at 06:30 local time. Requires the machine to be ON at that time.

setlocal
set TASK_NAME=FactWizard Daily Videos
set PYTHON_PATH=python
set WORKDIR=%~dp0
set LOG=%WORKDIR%task.log

echo Creating scheduled task "%TASK_NAME%"...

schtasks /Create /TN "%TASK_NAME%" /TR "\"%PYTHON_PATH%\" -u \"%WORKDIR%daily.py\" >> \"%LOG%\" 2>&1" /SC DAILY /ST 06:30 /F

if errorlevel 1 (
  echo FAILED to create task. Try running this script as Administrator.
  exit /b 1
)

echo.
echo Done. Task runs daily at 06:30.
echo To run it manually now:  python daily.py
echo To run without uploading: python daily.py --skip-upload
echo To check the task:      schtasks /Query /TN "%TASK_NAME%" /V /FO LIST
echo To delete the task:     schtasks /Delete /TN "%TASK_NAME%" /F
endlocal