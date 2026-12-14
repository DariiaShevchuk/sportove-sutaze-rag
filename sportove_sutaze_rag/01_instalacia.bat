@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    python -m venv .venv
) else (
    py -3 -m venv .venv
)
if errorlevel 1 goto chyba
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto chyba
echo.
echo Instalacia bola dokoncena. Dalsie kroky su v SPUSTENIE_UA.md.
pause
exit /b 0
:chyba
echo.
echo Instalacia sa nepodarila. Skontroluj Python 3.11 alebo novsi a internetove pripojenie.
pause
exit /b 1
