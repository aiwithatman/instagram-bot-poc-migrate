@echo off
REM Task Scheduler entry point. Uses an absolute python path because the
REM scheduler does not inherit the user PATH (that caused silent failures).
setlocal
set "PY=C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc\.venv\Scripts\python.exe"
set "DIR=C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc\youtube_factory"
cd /d "%DIR%"
"%PY%" -u "%DIR%\daily.py" %* --with-shorts >> "%DIR%\task.log" 2>&1
exit /b %errorlevel%
