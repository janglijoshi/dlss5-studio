@echo off
setlocal
REM Batch-render without the UI: double-click to choose videos, or drag videos/folders onto this file.
REM ===================== edit these =====================
REM Look: natural, subtle, cinematic, max, balanced
set "PRESET=natural"
REM 1x = native resolution, 2x = output at double resolution, etc.
set "UPSCALE=1x"
REM Before/after video: split, side, none
set "COMPARE=split"
REM Any extra options, e.g. --container MP4 --codec HEVC --quality Best
set "EXTRA=--container MP4"
REM ======================================================
call "%~dp0scripts\env.bat" || goto :end
"%PY%" "%~dp0src\dlss5_reprocess.py" %* --comfy-dir "%COMFY_DIR%" --preset %PRESET% --upscale %UPSCALE% --compare %COMPARE% %EXTRA%
:end
echo.
pause
