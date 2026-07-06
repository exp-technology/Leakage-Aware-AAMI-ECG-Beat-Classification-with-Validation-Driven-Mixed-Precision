@echo off
REM ============================================================
REM run_sweep.bat - run the FULL stage-1 sweep detached, logging to a file.
REM Resumes automatically (skips configs already in hardware_results.csv).
REM Log: %USERPROFILE%\hls_ecg_projects\sweep.log
REM ============================================================
if "%ECG_PART%"=="" set "ECG_PART=xck26-sfvc784-2LV-c"
set "SWEEP_LOG=%USERPROFILE%\hls_ecg_projects\sweep.log"
if not exist "%USERPROFILE%\hls_ecg_projects" mkdir "%USERPROFILE%\hls_ecg_projects"
echo Sweep started at %DATE% %TIME% (part=%ECG_PART%) > "%SWEEP_LOG%"
call "%~dp0run_synth.bat" --stage 1 >> "%SWEEP_LOG%" 2>&1
echo Sweep finished at %DATE% %TIME% >> "%SWEEP_LOG%"
