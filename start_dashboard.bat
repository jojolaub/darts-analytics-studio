@echo off
title Darts Analytics Studio - Local Server
chcp 65001 >nul
cd /d "%~dp0"

set PORT=8501
echo Starte Darts Analytics Studio auf http://localhost:%PORT% ...

if not exist "data\02_silver\matches.parquet" (
    echo Silver-Daten werden erstmalig aufgebaut...
    if exist ".venv\Scripts\python.exe" (
        ".venv\Scripts\python.exe" -m darts_stats.pipeline
    ) else (
        uv run python -m darts_stats.pipeline
    )
    if errorlevel 1 (
        echo Fehler beim Aufbau der Daten-Pipeline.
        pause
        exit /b 1
    )
)

REM Oeffnet den Standard-Browser nach 2 Sekunden automatisch auf http://localhost:8501
start "" /b cmd /c "timeout /t 2 /nobreak >nul && start http://localhost:%PORT%"

if exist ".venv\Scripts\streamlit.exe" (
    ".venv\Scripts\streamlit.exe" run app/dashboard.py --server.address=localhost --server.port=%PORT% --server.headless=true
) else (
    uv run streamlit run app/dashboard.py --server.address=localhost --server.port=%PORT% --server.headless=true
)

pause
