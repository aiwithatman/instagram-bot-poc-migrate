@echo off
cd /d "C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc"
set PYTHONIOENCODING=utf-8
.venv\Scripts\python.exe scripts\run_daily_batch.py %1 > logs\batch_%DATE:~-4,4%%DATE:~-7,2%%DATE:~-10,2%_%1_%TIME:~0,2%%TIME:~3,2%%TIME:~6,2%.log 2>&1
