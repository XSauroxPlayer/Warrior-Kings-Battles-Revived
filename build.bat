@echo off
rem Builds the DLL, the launcher and the game folder game\ (see README.md, Building).
rem Arguments are passed to tools\build.py, e.g. --steam "D:\SteamLibrary\steamapps\common\Warrior Kings Battles".
setlocal
cd /d "%~dp0"
call wrapper\build_uup.bat || exit /b 1
call launcher\build.bat || exit /b 1
python tools\build.py %* || exit /b 1
