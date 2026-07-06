# watch_power.ps1 - live dashboard for the step5_power (Vivado impl + power) run.
# Run in its own terminal:  powershell -ExecutionPolicy Bypass -File fpga\watch_power.ps1
# Ctrl+C to stop watching (does NOT stop the run).

$csv = "d:\OneDrive\College\S2-TaipeiTech\Lab\FPGA-ECG\fpga\power_results.csv"
# newest step5_power task output (per-candidate "implementing..." lines)
$taskdir = "$env:LOCALAPPDATA\Temp\claude\d--OneDrive-College-S2-TaipeiTech-Lab-FPGA-ECG\f259fc0d-30c8-4f56-8d2e-8aeef37d5a4f\tasks"
$TOTAL = 4   # candidates in the default set

while ($true) {
    Clear-Host
    Write-Host "===== KV260 power/energy (Vivado impl) =====" -ForegroundColor Cyan
    Write-Host (Get-Date)

    $done = 0
    if (Test-Path $csv) {
        $rows = Import-Csv $csv
        $done = ($rows | Where-Object { $_.status -eq 'ok' }).Count
    }
    $pct = [math]::Round(100 * $done / $TOTAL)
    $bar = ('#' * [int]($pct/5)).PadRight(20,'-')
    Write-Host ""
    Write-Host ("Completed: [{0}] {1}/{2}  ({3}%)" -f $bar, $done, $TOTAL, $pct) -ForegroundColor Green

    # currently implementing (from newest task output)
    $cur = "(starting...)"
    $out = Get-ChildItem $taskdir -Filter *.output -ErrorAction SilentlyContinue |
           Sort-Object LastWriteTime -Descending |
           Where-Object { Select-String -Path $_.FullName -Pattern "Step 5 power on" -Quiet } |
           Select-Object -First 1
    if ($out) {
        $m = Select-String -Path $out.FullName -Pattern "\[(.+?)\] implementing" |
             Select-Object -Last 1
        if ($m) { $cur = $m.Matches[0].Groups[1].Value }
    }
    $alive = (Get-Process -Name vivado -ErrorAction SilentlyContinue) -ne $null
    Write-Host ("Current  : {0}   [{1}]" -f $cur, $(if ($alive) {'Vivado RUNNING'} else {'idle'}))

    if ($done -gt 0) {
        Write-Host ""
        Import-Csv $csv | Select-Object model,reuse,latency_core_us,dynamic_power_W,total_power_W,energy_per_inf_uJ |
            Format-Table -AutoSize | Out-String | Write-Host
    }

    if ($done -ge $TOTAL) { Write-Host "ALL DONE." -ForegroundColor Yellow; break }
    Start-Sleep -Seconds 20
}
