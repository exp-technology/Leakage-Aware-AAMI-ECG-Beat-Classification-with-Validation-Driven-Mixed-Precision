@echo off
REM ============================================================
REM run_bitstream.bat  (Tahap 2: KV260 bitstream)
REM
REM 1) generate the VivadoAccelerator project (AXI wrapper + design.tcl)
REM 2) HLS synth + export IP  via vitis-run   (2026.1 has no vivado_hls)
REM 3) block design + bitstream via vivado -source design.tcl
REM
REM Usage:  fpga\run_bitstream.bat qkeras_c6_c6_d4_o8_a6 25
REM Log:    %USERPROFILE%\hls_ecg_projects\bitstream.log
REM ============================================================
setlocal
set "MODEL=%~1"
set "RF=%~2"
if "%MODEL%"=="" set "MODEL=qkeras_c6_c6_d4_o8_a6"
if "%RF%"==""    set "RF=25"

set "VITIS_SETTINGS=C:\AMDDesignTools\2026.1\Vitis\settings64.bat"
set "VIVADO_BIN=C:\AMDDesignTools\2026.1\Vivado\bin"
set "ECG_PY=C:\Users\natha\.conda\envs\ecg-fpga\python.exe"
REM SHORT path to stay under Windows 260-char MAX_PATH during Vivado gen
set "ECG_ACCEL_OUT=C:\kv\accel"
set "PRJ=C:\kv\accel"
set "LOG=%USERPROFILE%\hls_ecg_projects\bitstream.log"

echo ===== Tahap 2 KV260 bitstream: %MODEL% rf%RF% ===== > "%LOG%"
echo start %DATE% %TIME% >> "%LOG%"

echo [1/3] generating accelerator project ... >> "%LOG%"
"%ECG_PY%" -u "%~dp0gen_accel_project.py" %MODEL% %RF% >> "%LOG%" 2>&1
if not exist "%PRJ%\build_prj.tcl" ( echo ERROR: project not generated >> "%LOG%" & exit /b 1 )

echo [2/3] sourcing tools ... >> "%LOG%"
call "%VITIS_SETTINGS%" >> "%LOG%" 2>&1
set "PATH=%VIVADO_BIN%;%PATH%"

echo [2/3] HLS synth + export IP (vitis-run) ... >> "%LOG%"
pushd "%PRJ%"
REM `call` is REQUIRED: vitis-run/vivado are .bat; without it the parent script
REM terminates after the child .bat returns and step 3 never runs.
call vitis-run --tcl build_prj.tcl --mode hls >> "%LOG%" 2>&1

echo [3/3] block design + bitstream (vivado) ... >> "%LOG%"
call vivado -mode batch -notrace -source design.tcl >> "%LOG%" 2>&1
popd

echo done %DATE% %TIME% >> "%LOG%"
REM report where the bitstream landed
for /r "%PRJ%" %%f in (*.bit) do echo BITSTREAM: %%f >> "%LOG%"
endlocal
