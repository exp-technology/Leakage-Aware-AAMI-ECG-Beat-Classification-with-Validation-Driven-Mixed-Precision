@echo off
REM Run ONLY the Vivado block-design + bitstream step on an already-exported
REM accelerator project (skips HLS re-synth). Usage: run_bitstep3.bat <PRJDIR>
setlocal
set "PRJ=%~1"
if "%PRJ%"=="" set "PRJ=%USERPROFILE%\hls_ecg_projects\qkeras_c6_c6_d4_o8_a6_rf25_kv260accel"
set "LOG=%USERPROFILE%\hls_ecg_projects\bitstream_step3.log"
call "C:\AMDDesignTools\2026.1\Vitis\settings64.bat"
set "PATH=C:\AMDDesignTools\2026.1\Vivado\bin;%PATH%"
echo ===== bitstream step3 start %DATE% %TIME% ===== > "%LOG%"
pushd "%PRJ%"
call vivado -mode batch -notrace -source design.tcl >> "%LOG%" 2>&1
popd
echo ===== done %DATE% %TIME% ===== >> "%LOG%"
for /r "%PRJ%" %%f in (*.bit) do echo BITSTREAM: %%f >> "%LOG%"
endlocal
