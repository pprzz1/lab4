$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Check { if ($LASTEXITCODE -ne 0) { throw 'Command failed' } }
$py = '.\.venv\Scripts\python.exe'
if (!(Test-Path $py)) { throw 'Create .venv first (see README)' }
New-Item -ItemType Directory -Force results | Out-Null
if (Test-Path results/measurements.csv) { Move-Item results/measurements.csv "results/measurements_$(Get-Date -Format yyyyMMdd_HHmmss).csv" }
foreach ($mode in @('sync','blocking','async')) {
    $env:MODE = $mode
    docker compose up -d --wait --no-deps --force-recreate search; Check
    foreach ($c in @(1,10,40,80)) {
        & $py load.py --clients $c --version $mode --output results/measurements.csv; Check
        Start-Sleep -Seconds 5
        # Clear outstanding requests, especially in the blocking version.
        docker compose up -d --wait --no-deps --force-recreate search; Check
    }
    & $py load.py --rate 5 --version $mode --output results/measurements.csv; Check
}
