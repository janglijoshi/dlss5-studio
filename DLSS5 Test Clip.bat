@echo off
setlocal
REM Renders only the first few seconds so you can judge the look quickly.
REM Double-click to choose a video, or drag a video onto this file.
REM ===================== edit these =====================
set "PRESET=natural"
set "UPSCALE=1x"
REM number of frames to render, 240 = 4 s at 60 fps
set "FRAMES=240"
REM ======================================================
call "%~dp0scripts\env.bat" || goto :end
"%PY%" "%~dp0src\dlss5_reprocess.py" %* --comfy-dir "%COMFY_DIR%" --preset %PRESET% --upscale %UPSCALE% --test %FRAMES% --compare split --container MP4 --overwrite
:end
echo.
pause
