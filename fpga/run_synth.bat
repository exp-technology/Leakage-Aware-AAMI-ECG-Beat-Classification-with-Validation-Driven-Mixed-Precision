@echo off
REM ============================================================
REM run_synth.bat - source Vitis 2026.1 onto PATH, then run the
REM hls4ml driver in the ecg-fpga conda env.
REM
REM Usage (from repo root, in cmd or PowerShell):
REM   fpga\run_synth.bat --stage 1 --reuse 1 5 25 100
REM   fpga\run_synth.bat --stage 1 --models qkeras_c4_c4_d4_o8_a6 --reuse 1
REM
REM Override paths with env vars VITIS_SETTINGS / ECG_PY if your install differs.
REM ============================================================
setlocal

if "%VITIS_SETTINGS%"=="" set "VITIS_SETTINGS=C:\AMDDesignTools\2026.1\Vitis\settings64.bat"
if "%ECG_PY%"=="" set "ECG_PY=C:\Users\natha\.conda\envs\ecg-fpga\python.exe"

if not exist "%VITIS_SETTINGS%" (
    echo [ERROR] Vitis settings not found: %VITIS_SETTINGS%
    echo Set VITIS_SETTINGS to your Vitis settings64.bat
    exit /b 1
)

echo Sourcing Vitis: %VITIS_SETTINGS%
call "%VITIS_SETTINGS%"

where vitis-run >nul 2>&1
if errorlevel 1 (
    echo [ERROR] vitis-run still not on PATH after sourcing settings.
    exit /b 1
)
echo vitis-run found. Launching driver...

REM -u = unbuffered stdout so [i/N] progress markers appear live in logs
"%ECG_PY%" -u "%~dp0hls4ml_zcu102.py" %*
endlocal
