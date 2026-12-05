$ErrorActionPreference = "Stop"
$branch = (git config --local --get workflow.branch).Trim()
$current = (git branch --show-current).Trim()

if ($current -ne $branch) { throw "Sai nhanh! Hien tai la '$current', hay chay .\scripts\1.ps1" }
Write-Host "`n[OK] Dung nhanh '$branch'. Co the bat dau code!" -ForegroundColor Green
git status --short