@echo off
rem Builds wrapper\out\d3d8.dll (32-bit) from AdrienTD's WK Universal Unofficial Patch sources plus our fixes.
setlocal
cd /d "%~dp0"
call "%ProgramFiles%\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars32.bat" >nul || exit /b 1
set PATCH_VERSION_DEFINES=/DPATCH_VERSION_MAJOR=0 /DPATCH_VERSION_MINOR=95
if not exist out\ mkdir out
rc /nologo /DPATCHVER=0,95,0,0 /Foout\resource.res resource.rc || exit /b 1
cl /nologo /c /Foout\ /EHsc /Ox /LD /MT %PATCH_VERSION_DEFINES% *.cpp || exit /b 1
link /nologo /DLL /DEF:d3d8.def /OUT:out\d3d8.dll /MAP out\*.obj out\resource.res user32.lib version.lib ole32.lib strmiids.lib shell32.lib winmm.lib advapi32.lib || exit /b 1
