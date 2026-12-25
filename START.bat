@echo off
setlocal EnableExtensions
REM ============================================================
REM  E_The_Real Software Hub — double-click this file
REM
REM  A PC with no Python still has a fake python.exe here:
REM    %LocalAppData%\Microsoft\WindowsApps\python.exe
REM  That file is empty. Running it makes Windows say
REM  "The system cannot execute the specified program"
REM  and sets error 9020. It is not Python, so ignore it
REM  and install the real one.
REM ============================================================
cd /d "%~dp0"
title E_The_Real Software Hub

echo.
echo === E_The_Real Software Hub ===
echo Leave this window open. It will close by itself when you close the hub.
echo.

call :FindRealPython
if defined PYEXE goto :RunHub

echo Python is not installed on this PC.
echo Installing Python 3.12 now. This can take a few minutes.
echo.
echo If a blue Windows window says the app was blocked:
echo   click More info, then Run anyway.
echo If a question asks to allow changes, click Yes.
echo.

call :InstallPython
call :FindRealPython
if defined PYEXE goto :RunHub

echo.
echo Python still did not install.
echo.
echo Do these steps, then double-click START.bat again:
echo   1. Open https://www.python.org/downloads/release/python-31210/
echo   2. Under Files, download Windows installer (64-bit)
echo   3. Run it. Check the box "Add python.exe to PATH"
echo   4. Click Install Now
echo.
pause
exit /b 1

:RunHub
echo Using Python:
echo   %PYEXE%
"%PYEXE%" -c "import tkinter" >nul 2>&1
if errorlevel 1 (
  echo.
  echo This Python cannot open windows ^(tkinter is missing^).
  echo Reinstall Python 3.12 from python.org and include Tcl/Tk.
  echo.
  pause
  exit /b 1
)

echo Starting hub...
"%PYEXE%" "%~dp0hub.py"
set EXITCODE=%ERRORLEVEL%
if not "%EXITCODE%"=="0" (
  echo.
  echo Hub exited with code %EXITCODE%.
  pause
)
exit /b %EXITCODE%

REM ----------------------------------------------------------------
REM  Find a real python.exe. Never accept the Windows Store stub.
REM ----------------------------------------------------------------
:FindRealPython
set "PYEXE="
where.exe py >nul 2>&1
if not errorlevel 1 (
  for /f "delims=" %%P in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do (
    call :AcceptPython "%%P"
    if defined PYEXE exit /b 0
  )
)
for %%N in (python.exe python3.exe) do (
  where.exe %%N >nul 2>&1
  if not errorlevel 1 (
    for /f "delims=" %%P in ('where.exe %%N 2^>nul') do (
      call :AcceptPython "%%P"
      if defined PYEXE exit /b 0
    )
  )
)
for %%D in (
  "%LocalAppData%\Programs\Python\Python312\python.exe"
  "%LocalAppData%\Programs\Python\Python313\python.exe"
  "%LocalAppData%\Programs\Python\Python311\python.exe"
  "%LocalAppData%\Programs\Python\Python314\python.exe"
  "%LocalAppData%\Programs\Python\Python310\python.exe"
  "%ProgramFiles%\Python312\python.exe"
  "%ProgramFiles%\Python313\python.exe"
  "%ProgramFiles%\Python311\python.exe"
  "%ProgramFiles%\Python314\python.exe"
  "%ProgramFiles%\Python310\python.exe"
) do (
  call :AcceptPython %%D
  if defined PYEXE exit /b 0
)
exit /b 1

:AcceptPython
set "CAND=%~1"
if not defined CAND exit /b 1
echo %CAND% | %SystemRoot%\System32\findstr.exe /I /C:"WindowsApps" >nul && exit /b 1
if not exist "%CAND%" exit /b 1
for %%Z in ("%CAND%") do if %%~zZ LSS 10000 exit /b 1
"%CAND%" -c "import sys; raise SystemExit(0 if sys.version_info>=(3,9) else 1)" >nul 2>&1
if errorlevel 1 exit /b 1
set "PYEXE=%CAND%"
exit /b 0

REM ----------------------------------------------------------------
REM  Install Python for the current user. No admin password needed
REM  for the direct python.org install.
REM ----------------------------------------------------------------
:InstallPython
set "PYVER=3.12.10"
set "PYARCH=amd64"
if /I "%PROCESSOR_ARCHITECTURE%"=="ARM64" set "PYARCH=arm64"
if /I "%PROCESSOR_ARCHITECTURE%"=="x86" (
  if "%PROCESSOR_ARCHITEW6432%"=="" set "PYARCH=win32"
)
if /I "%PYARCH%"=="win32" (
  set "PYFILE=python-%PYVER%.exe"
) else (
  set "PYFILE=python-%PYVER%-%PYARCH%.exe"
)
set "PYURL=https://www.python.org/ftp/python/%PYVER%/%PYFILE%"
set "INSTALLER=%TEMP%\%PYFILE%"

where winget >nul 2>&1
if not errorlevel 1 (
  winget --version >nul 2>&1
  if not errorlevel 1 (
    echo Trying Windows winget first...
    winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements --scope user --disable-interactivity
    call :FindRealPython
    if defined PYEXE exit /b 0
    echo winget did not leave a working Python. Downloading the installer...
    echo.
  )
)

echo Downloading %PYFILE%
echo   %PYURL%
if exist "%INSTALLER%" del /f /q "%INSTALLER%"
curl.exe -L --fail --retry 3 -o "%INSTALLER%" "%PYURL%"
if errorlevel 1 (
  echo curl failed. Trying PowerShell download...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-WebRequest -Uri '%PYURL%' -OutFile '%INSTALLER%' -UseBasicParsing; exit 0 } catch { Write-Host $_.Exception.Message; exit 1 }"
)
if not exist "%INSTALLER%" (
  echo Download failed.
  exit /b 1
)
for %%Z in ("%INSTALLER%") do if %%~zZ LSS 10000000 (
  echo Download looks too small to be the Python installer.
  exit /b 1
)

echo.
echo Installing Python. Watch this window. Do not close it.
echo.
"%INSTALLER%" /passive InstallAllUsers=0 PrependPath=1 Include_pip=1 Include_tcltk=1 Include_test=0 Include_launcher=0 CompileAll=0
set INSTEXIT=%ERRORLEVEL%
echo Installer finished with code %INSTEXIT%.
if "%INSTEXIT%"=="0" exit /b 0
if "%INSTEXIT%"=="3010" exit /b 0

echo.
echo The quiet install did not finish. Opening the Python setup window.
echo Check "Add python.exe to PATH", then click Install Now.
echo Close the setup window when it says Setup was successful.
echo.
"%INSTALLER%" InstallAllUsers=0 PrependPath=1 Include_pip=1 Include_tcltk=1 Include_test=0 Include_launcher=0
exit /b 0
