$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
docker build -t retech-khmt2:2.3 .
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
$id = docker run -d --rm -p 127.0.0.1::8000 -e AUDIT_MODE=replay -e REPLAY_MARKET=1 retech-khmt2:2.3
if ($LASTEXITCODE -ne 0) { throw 'Container did not start' }
try {
    $addr = docker port $id 8000/tcp
    $ok = $false
    foreach ($attempt in 1..30) {
        try {
            $health = Invoke-RestMethod -Uri "http://$addr/health" -TimeoutSec 2
            if ($health.status -eq 'ok' -and $health.audit_mode -eq 'replay' -and $health.market) { $ok = $true; break }
        } catch { Start-Sleep -Seconds 1 }
    }
    if (-not $ok) { docker logs $id; throw 'Health check failed' }
    docker exec $id python -m pytest -q tests/test_khmt2_backend/test_release23.py
    if ($LASTEXITCODE -ne 0) { throw 'Container test failed' }
    Write-Output 'PASS Docker'
} finally {
    docker stop $id | Out-Null
}
