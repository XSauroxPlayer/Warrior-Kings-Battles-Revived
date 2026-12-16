@echo off
rem Builds launcher\out\WKB Revived.exe.
setlocal
cd /d "%~dp0"
call "%ProgramFiles%\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars32.bat" >nul || exit /b 1
if not exist out\ mkdir out
cl /nologo /O1 /MT /W4 /EHsc /utf-8 /Foout\ launcher.cpp /Fe"out\WKB Revived.exe" /link /SUBSYSTEM:WINDOWS /MANIFEST:EMBED user32.lib gdi32.lib comctl32.lib || exit /b 1
