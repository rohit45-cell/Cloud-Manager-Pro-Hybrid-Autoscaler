@echo off
title Cloud System - Cleanup
color 0C

echo ========================================
echo   Cloud System - Cleanup Utility
echo ========================================
echo.
echo ⚠️  WARNING: This will remove temporary files and logs
echo.

choice /C YN /M "Are you sure you want to proceed"
if errorlevel 2 (
    echo Operation cancelled
    pause
    exit /b 0
)

echo.
echo 🧹 Cleaning up...

:: Remove Python cache files
if exist __pycache__ rmdir /s /q __pycache__
for /d /r . %%d in (__pycache__) do @if exist "%%d" rmdir /s /q "%%d"

:: Remove log files
if exist *.log del *.log

:: Remove temporary files
if exist temp del /q temp
if exist *.tmp del /q *.tmp

echo ✅ Cleanup completed!
pause