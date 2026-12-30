@echo off
cd /d %~dp0
rem an update left a new launcher: swap it in and run that one instead
if exist start.bat.next (
  move /y start.bat.next start.bat >nul
  call "%~f0"
  exit /b
)
rem use the venv's python directly so the folder can be moved around
set PY=.venv\Scripts\python.exe
if exist %PY% (
  %PY% -c "import sys" 2>nul || rmdir /s /q .venv
)
if not exist %PY% (
  echo Setting up Python for the village, first run takes a minute...
  python -m venv .venv
)
rem the Update button restarts the village through here (exit code 42)
:run
%PY% -m pip install -q --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo.
  echo Installing the requirements failed. Read the message above.
  pause
  exit /b 1
)
rem keep Rojo syncing workspace/ into Studio in its own small window
where rojo >nul 2>nul
if not errorlevel 1 if not defined ROJO_STARTED (
  set ROJO_STARTED=1
  rem first time only: put Rojo's Studio plugin in Studio (restart Studio after)
  if not exist "%LOCALAPPDATA%\Roblox\Plugins\RojoManagedPlugin.rbxm" (
    pushd "%~dp0workspace"
    rojo plugin install && echo Installed the Rojo plugin. Restart Roblox Studio, then Plugins tab - Rojo - Connect.
    popd
  )
  start "Rojo serve - leave open" /MIN /D "%~dp0workspace" rojo serve
)
%PY% app.py
if %errorlevel%==42 (
  echo.
  echo Updated! Starting the new version...
  if exist start.bat.next (
    move /y start.bat.next start.bat >nul
    call "%~f0"
    exit /b
  )
  goto run
)
if errorlevel 1 (
  echo.
  echo The village stopped with an error. Read the message above.
  pause
)
