@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Najprv spusti 01_instalacia.bat.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" setup_models.py
if errorlevel 1 (
    echo Stahovanie sa nepodarilo. Skontroluj, ci je Ollama nainstalovana a spustena.
    pause
    exit /b 1
)
echo Modely su pripravene. Teraz spusti 03_spustit.bat.
pause
