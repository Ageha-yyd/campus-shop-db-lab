@echo off
setlocal
cd /d "%~dp0"
if exist "stage3\tools\launch.ps1" goto run
for /d %%D in ("%~dp0*") do if exist "%%~fD\stage3\tools\launch.ps1" cd /d "%%~fD"
:run
powershell -NoProfile -ExecutionPolicy Bypass -File "stage3\tools\launch.ps1"
if errorlevel 1 pause
