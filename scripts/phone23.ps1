param([Parameter(Mandatory=$true)][ipaddress]$Ip,[switch]$Real)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$py = '.\.venv\Scripts\python.exe'
$mode = 'replay'
$env:LIVE_REPLAY = '1'
if ($Real) {
    $mode = 'real'
    if (-not (Test-Path .env) -and -not $env:GEMINI_API_KEY) {
        & $py -m backend.setup_gemini
        if ($LASTEXITCODE -ne 0) { exit 1 }
    }
}
& $py -m tests.test_khmt2_backend.start_demo --mode $mode --market --ip ($Ip.IPAddressToString) --https --port 8003
exit $LASTEXITCODE
