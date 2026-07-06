# watch_progress.ps1 - live dashboard for the stage-1 sweep.
# Run in its own terminal:  powershell -ExecutionPolicy Bypass -File fpga\watch_progress.ps1
# Ctrl+C to stop watching (does NOT stop the sweep).

$csv = "d:\OneDrive\College\S2-TaipeiTech\Lab\FPGA-ECG\fpga\hardware_results.csv"
$log = "$env:USERPROFILE\hls_ecg_projects\sweep.log"
$TOTAL = 20   # 5 models x 4 reuse

while ($true) {
    Clear-Host
    Write-Host "===== ECG-FPGA stage-1 sweep =====" -ForegroundColor Cyan
    Write-Host (Get-Date)

    # completed configs from CSV
    $rows = @()
    if (Test-Path $csv) { $rows = Import-Csv $csv | Where-Object { $_.status -eq 'ok' -and $_.hls_cycles } }
    $done = $rows.Count
    $pct  = [math]::Round(100 * $done / $TOTAL)
    $bar  = ('#' * [int]($pct/5)).PadRight(20)
    Write-Host ""
    Write-Host ("Progress: [{0}] {1}/{2}  ({3}%)" -f $bar, $done, $TOTAL, $pct) -ForegroundColor Green

    # currently-synthesizing config (last build_prj.tcl sourced)
    $cur = "(starting...)"
    if (Test-Path $log) {
        $m = Select-String -Path $log -Pattern "hls_ecg_projects[\\/](.+?)[\\/]build_prj" -ErrorAction SilentlyContinue
        if ($m) { $cur = $m[-1].Matches[0].Groups[1].Value }
    }
    $alive = (Get-Process -Name vitis_hls,vitis-run -ErrorAction SilentlyContinue) -ne $null
    Write-Host ("Current : {0}   [{1}]" -f $cur, $(if ($alive) {'RUNNING'} else {'idle'}))

    # results table
    if ($done -gt 0) {
        Write-Host ""
        $rows | Select-Object model,reuse,latency_core_us,LUT,FF,DSP,BRAM_18K |
            Format-Table -AutoSize | Out-String | Write-Host
    }

    if ($done -ge $TOTAL) { Write-Host "ALL DONE." -ForegroundColor Yellow; break }
    Start-Sleep -Seconds 15
}
