@echo off
if not exist venv\Scripts\activate.bat (
  echo Setup has not been run yet. Run .\setup.bat first.
  exit /b 1
)
call venv\Scripts\activate.bat
python manage.py runserver
