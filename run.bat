@echo off
setlocal
cd /d "%~dp0"

if not exist "backend\.venv\Scripts\python.exe" (
  echo Creating Python virtual environment...
  py -m venv backend\.venv
  if errorlevel 1 exit /b 1
)
call backend\.venv\Scripts\activate.bat
python -m pip install -r backend\requirements.txt
if errorlevel 1 exit /b 1

if not exist "frontend\node_modules" (
  echo Installing Angular dependencies...
  pushd frontend
  call npm install
  popd
  if errorlevel 1 exit /b 1
)

start "IDEA API :8000" cmd /k "cd /d ""%~dp0"" && call backend\.venv\Scripts\activate.bat && python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000"
start "IDEA Angular :4200" cmd /k "cd /d ""%~dp0frontend"" && npm start -- --host 127.0.0.1"
echo Backend: http://127.0.0.1:8000/docs
echo Frontend: http://127.0.0.1:4200
