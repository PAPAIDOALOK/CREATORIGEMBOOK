@echo off
rem Reinicia a interface do CREATORIGEMBOOK: fecha o que estiver ouvindo na porta 5000 e abre a interface de novo.
cd /d "%~dp0"
for /f "tokens=5" %%p in ('netstat -ano ^| findstr "127.0.0.1:5000" ^| findstr "LISTENING"') do taskkill /PID %%p /F
timeout /t 2 /nobreak >nul
start "CREATORIGEMBOOK interface" cmd /k ".\venv\Scripts\python.exe -X utf8 ui\app.py"
