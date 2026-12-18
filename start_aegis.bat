@echo off
color 0b
cd /d "%~dp0"
echo ================================================================
echo     SHA PHISHING DETECTION - COMPLETE SETUP
echo ================================================================
echo.
echo [1/3] Setting up backend environment...
echo.

cd backend_legacy

:: Create virtual environment if it doesn't exist
IF NOT EXIST "venv" (
    echo Creating virtual environment and installing packages...
    python -m venv venv
    venv\Scripts\python.exe -m pip install --upgrade pip
    venv\Scripts\pip.exe install -r requirements.txt flask-socketio
)

:: Check if database tables exist
echo Checking database tables...
venv\Scripts\python.exe -c "from app import create_app, db; app = create_app('development'); app.app_context().push(); db.create_all(); print('Tables OK')" 2>nul
if %errorlevel% neq 0 (
    echo WARNING: Could not verify tables. Continuing anyway...
)

cd ..

echo.
echo [2/3] Starting SHA Backend Server (Port 5000)...
echo.

:: Start the unified Flask server in a new window
start "SHA Backend Server" cmd /k "cd backend_legacy && set FLASK_APP=run.py && set FLASK_ENV=development && venv\Scripts\python.exe run.py"

echo.
echo [3/3] Opening SHA Dashboard in your browser...
echo.

:: Wait for server to start, then open the backend URL (which serves the frontend)
start /B cmd /c "timeout /t 5 /nobreak > nul && start http://localhost:5000"

echo.
echo ================================================================
echo     SHA PHISHING DETECTION - SERVER RUNNING
echo ================================================================
echo.
echo Server Dashboard:  http://localhost:5000
echo.
echo Close the "SHA Backend Server" window to stop the server.
echo ================================================================
echo.
pause
