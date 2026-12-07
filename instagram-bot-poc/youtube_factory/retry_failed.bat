@echo off
REM Rebuild the 3 videos the 2026-10-20 06:30 run failed on (build only).
setlocal
set "PY=C:\Users\Ashish\AppData\Local\Programs\Python\Python311\python.exe"
set "DIR=C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc\youtube_factory"
cd /d "%DIR%"
echo ==== RETRY RUN start %date% %time% >> "%DIR%\retry.log"
"%PY%" -u "%DIR%\daily.py" --niche animal --topic "The Tardigrade Survives Space, Volcanoes and Nuclear Bombs" --skip-upload >> "%DIR%\retry.log" 2>&1
echo ==== TARDIGRADE exit %errorlevel% %time% >> "%DIR%\retry.log"
"%PY%" -u "%DIR%\daily.py" --niche history --topic "The Aztecs Built a Floating City and Lost It in Days" --shorts --skip-upload >> "%DIR%\retry.log" 2>&1
echo ==== AZTECS exit %errorlevel% %time% >> "%DIR%\retry.log"
"%PY%" -u "%DIR%\daily.py" --niche animal --topic "The Platypus Is a Mammal That Lays Eggs and Has Venom Spurs" --shorts --skip-upload >> "%DIR%\retry.log" 2>&1
echo ==== PLATYPUS exit %errorlevel% %time% >> "%DIR%\retry.log"
echo ==== RETRY ALL DONE %time% >> "%DIR%\retry.log"
exit /b 0
