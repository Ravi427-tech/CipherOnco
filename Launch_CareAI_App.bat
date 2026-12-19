@echo off
title CareAI Oncology Platform - Workstation Launcher
cd /d "%~dp0"
echo ======================================================================
echo           CareAI Oncology Platform - Hospital Workstation
echo ======================================================================
echo.
echo Launching CareAI Standalone Clinical Workstation Window...
python desktop_app.py
if %ERRORLEVEL% NEQ 0 (
    echo [Fallback] Opening in default browser...
    start http://localhost:8501
    python -m streamlit run frontend/app.py
)
