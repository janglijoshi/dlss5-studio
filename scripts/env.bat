@echo off
REM Finds ComfyUI and its Python for the launchers. Sets COMFY_DIR and PY.
REM Search order (same as the Python code):
REM   1. DLSS5_COMFY_DIR environment variable
REM   2. COMFY_DIR=... in config.txt (written by install.bat)
REM   3. ComfyUI_windows_portable inside this project folder
REM   4. C:\ComfyUI_windows_portable
set "ROOT=%~dp0.."
set "COMFY_DIR="
if defined DLSS5_COMFY_DIR set "COMFY_DIR=%DLSS5_COMFY_DIR%"
if defined COMFY_DIR goto :check
if not exist "%ROOT%\config.txt" goto :local
for /f "usebackq eol=# tokens=1,* delims==" %%a in ("%ROOT%\config.txt") do if /i "%%a"=="COMFY_DIR" set "COMFY_DIR=%%b"
if not defined COMFY_DIR goto :local
if exist "%COMFY_DIR%\python_embeded\python.exe" goto :check
echo  Note: COMFY_DIR in config.txt does not exist any more - looking elsewhere.
set "COMFY_DIR="
:local
if exist "%ROOT%\ComfyUI_windows_portable\python_embeded\python.exe" set "COMFY_DIR=%ROOT%\ComfyUI_windows_portable"
if defined COMFY_DIR goto :check
if exist "C:\ComfyUI_windows_portable\python_embeded\python.exe" set "COMFY_DIR=C:\ComfyUI_windows_portable"
if defined COMFY_DIR goto :check
echo.
echo  ComfyUI was not found.
echo  Run install.bat first, or put the path of your ComfyUI portable folder
echo  into config.txt like this:   COMFY_DIR=D:\ComfyUI_windows_portable
echo.
exit /b 1
:check
set "PY=%COMFY_DIR%\python_embeded\python.exe"
if exist "%PY%" exit /b 0
echo.
echo  python_embeded was not found in "%COMFY_DIR%".
echo  Check COMFY_DIR in config.txt, or run install.bat again.
echo.
exit /b 1
