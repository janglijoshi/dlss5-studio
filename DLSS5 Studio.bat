@echo off
setlocal
title DLSS 5 Studio
REM Opens DLSS 5 Studio in your browser. Keep this window open while you work.
call "%~dp0scripts\env.bat" || goto :end
"%PY%" "%~dp0src\dlss5_studio.py" --comfy-dir "%COMFY_DIR%" %*
:end
echo.
pause
