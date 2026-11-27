$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force results | Out-Null
$py = (Resolve-Path '.\.venv\Scripts\python.exe').Path
$env:MODE = 'sync'
foreach ($kind in @('cpu','idle')) {
    docker compose up -d --wait --no-deps --force-recreate search
    if ($LASTEXITCODE -ne 0) { throw 'Search startup failed' }
    $job = Start-Process -FilePath $py -ArgumentList 'load.py --clients 10 --duration 70 --warmup 10' -PassThru -NoNewWindow
    Start-Sleep -Seconds 10
    $extra = @()
    if ($kind -eq 'idle') { $extra = @('--idle') }
    docker compose exec -T -u root search py-spy record -o "/tmp/sync_$kind.svg" --pid 1 --duration 60 @extra
    if ($LASTEXITCODE -ne 0) { throw 'Profiling failed' }
    docker compose cp "search:/tmp/sync_$kind.svg" "results/sync_$kind.svg"
    $job.WaitForExit()
}
$env:MODE = 'blocking'
docker compose up -d --wait --no-deps --force-recreate search
if ($LASTEXITCODE -ne 0) { throw 'Search startup failed' }
$job = Start-Process -FilePath $py -ArgumentList 'load.py --clients 10 --duration 15 --warmup 0' -PassThru -NoNewWindow
Start-Sleep -Seconds 2
docker compose exec -T -u root search py-spy dump --pid 1 | Out-File -Encoding utf8 results/blocking_dump.txt
$job.WaitForExit()
