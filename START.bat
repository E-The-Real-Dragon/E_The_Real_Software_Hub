@echo off
REM ============================================================
REM  E_The_Real Software Hub — double-click this file
REM ============================================================
cd /d "%~dp0"

echo.
echo === E_The_Real Software Hub ===
echo.

where python >nul 2>&1
if errorlevel 1 (
  echo Python not found. Trying winget install Python 3.12...
  echo.
  winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements --scope user
  if errorlevel 1 (
    echo.
    echo Could not install Python automatically.
    echo Install Python 3 from https://www.python.org/downloads/
    echo Check "Add Python to PATH", then double-click START.bat again.
    echo.
    pause
    exit /b 1
  )
  echo Refreshing PATH...
  call "%ProgramFiles%\Python312\python.exe" --version >nul 2>&1 && set "PATH=%ProgramFiles%\Python312;%ProgramFiles%\Python312\Scripts;%PATH%"
  call "%LocalAppData%\Programs\Python\Python312\python.exe" --version >nul 2>&1 && set "PATH=%LocalAppData%\Programs\Python\Python312;%LocalAppData%\Programs\Python\Python312\Scripts;%PATH%"
)

where python >nul 2>&1
if errorlevel 1 (
  echo Python is still not on PATH. Close this window, open a NEW command window, or log off and on, then run START.bat again.
  pause
  exit /b 1
)

echo Starting hub...
python hub.py
set EXITCODE=%ERRORLEVEL%
if not "%EXITCODE%"=="0" (
  echo.
  echo Hub exited with code %EXITCODE%.
  pause
)
exit /b %EXITCODE%
