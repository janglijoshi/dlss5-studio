@echo off
setlocal
title DLSS 5 Studio - installer
REM Sets up everything this project needs. Safe to run again (it skips finished steps).
REM Options: install.bat -ComfyDir "D:\path\to\ComfyUI_windows_portable"   use an existing ComfyUI
REM          install.bat -Update                                            refresh the DLSS5 node pack
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install.ps1" %*
echo.
pause
