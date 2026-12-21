@echo off
REM One-time setup for Windows. Run from the backend folder:  .\setup.bat
set PY=
py --version >nul 2>nul && set PY=py
if not defined PY python --version >nul 2>nul && set PY=python
if not defined PY (
  echo.
  echo Python is NOT installed. Install it from python.org ^(tick "Add python.exe to PATH"^),
  echo then close this window, open a new PowerShell and run setup.bat again.
  exit /b 1
)
%PY% -m venv venv || goto :fail
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt || goto :fail
python manage.py migrate || goto :fail
python manage.py seed_users || goto :fail
echo.
echo Setup complete. Start the server with:  .\run.bat
exit /b 0

:fail
echo.
echo Setup FAILED. Read the error above.
exit /b 1
