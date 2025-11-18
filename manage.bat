@echo off
title Cloud System - Management
color 0D

:menu
cls
echo ========================================
echo   Cloud Management System - Management
echo ========================================
echo.
echo 1. Start Server
echo 2. Run Tests
echo 3. Install/Update Dependencies
echo 4. Check System Status
echo 5. View Logs
echo 6. Backup Configuration
echo 7. Exit
echo.

choice /C 1234567 /M "Select option"
set OPTION=%errorlevel%

if %OPTION%==1 goto start_server
if %OPTION%==2 goto run_tests
if %OPTION%==3 goto install_deps
if %OPTION%==4 goto check_status
if %OPTION%==5 goto view_logs
if %OPTION%==6 goto backup_config
if %OPTION%==7 goto exit

:start_server
call run.bat
goto menu

:run_tests
call test.bat
goto menu

:install_deps
call install.bat
goto menu

:check_status
call cloud_env\Scripts\activate
python -c "import requests; r=requests.get('http://localhost:5000/api/dashboard', timeout=5); print('✅ Server is running' if r.status_code==200 else '❌ Server not responding')"
if errorlevel 1 echo ❌ Cannot connect to server
pause
goto menu

:view_logs
if exist "cloud_system.log" (
    echo 📋 Showing last 20 lines of log:
    echo ==================================
    tail -n 20 cloud_system.log
) else (
    echo No log file found
)
pause
goto menu

:backup_config
set BACKUP_FOLDER=backup_%date:~-4,4%%date:~-10,2%%date:~-7,2%_%time:~0,2%%time:~3,2%
mkdir %BACKUP_FOLDER%
copy app.py %BACKUP_FOLDER%\
copy requirements.txt %BACKUP_FOLDER%\
copy *.bat %BACKUP_FOLDER%\
echo ✅ Configuration backed up to %BACKUP_FOLDER%
pause
goto menu

:exit
echo Thank you for using Cloud Management System!
pause
exit /b 0