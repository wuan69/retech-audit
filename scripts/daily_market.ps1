param([ValidateSet('Install','Remove','Status','Run')][string]$Mode = 'Status')
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $root
$name = 'ReTech-KHMT2-Market-24'
$python = Join-Path $root '.venv\Scripts\python.exe'
if ($Mode -eq 'Run') {
    $env:PYTHONUTF8 = '1'
    & $python -m backend.market_refresh --if-due --wear
    exit $LASTEXITCODE
}
if ($Mode -eq 'Remove') {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
    Write-Host 'Removed. Price history retained.'
    exit 0
}
if ($Mode -eq 'Install') {
    if (!(Test-Path -LiteralPath $python)) { throw 'Run RUN.cmd first.' }
    $existing = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
    if ($existing) { throw 'Task already exists. Check Status or use Remove before moving folders.' }
    $user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
    $action = New-ScheduledTaskAction -Execute "$PSHOME\powershell.exe" -WorkingDirectory $root -Argument ('-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy RemoteSigned -File "' + $PSCommandPath + '" -Mode Run')
    $triggers = @((New-ScheduledTaskTrigger -Daily -At '08:00'), (New-ScheduledTaskTrigger -AtLogOn -User $user))
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 30) -ExecutionTimeLimit (New-TimeSpan -Hours 1)
    Register-ScheduledTask -TaskName $name -Principal $principal -Action $action -Trigger $triggers -Settings $settings | Out-Null
    Start-ScheduledTask -TaskName $name
}
Get-ScheduledTask -TaskName $name | Select-Object TaskName,State
Get-ScheduledTaskInfo -TaskName $name | Format-List LastRunTime,LastTaskResult,NextRunTime
