@echo off
setlocal
call "%~dp0scripts\env.bat" || goto :end
echo Using ComfyUI at: %COMFY_DIR%
echo.
echo === 1/2  ComfyUI + DLSS5 nodes ===
"%PY%" "%~dp0src\dlss5_reprocess.py" --check --comfy-dir "%COMFY_DIR%"
echo.
echo === 2/2  DLSS 5 runtime selftest (5 synthetic frames on your GPU) ===
"%PY%" "%~dp0src\dlss5_reprocess.py" --selftest --comfy-dir "%COMFY_DIR%"
:end
echo.
pause
