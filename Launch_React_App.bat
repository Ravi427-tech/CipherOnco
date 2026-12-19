@echo off
title CareAI Oncology Platform - React + FastAPI Launcher
cd /d "%~dp0"
echo ======================================================================
echo           CareAI Oncology Platform - React.js Hospital SaaS
echo ======================================================================
echo.
echo 1. Starting FastAPI Clinical Backend Server (Port 8000)...
start "CareAI FastAPI Backend" cmd /k "..\venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload"

echo 2. Starting React.js Frontend Dev Server (Port 5173)...
cd frontend-react
start "CareAI React Frontend" cmd /k "npm run dev"

echo.
echo Opening http://localhost:5173 in default web browser...
timeout /t 3 >nul
start http://localhost:5173
