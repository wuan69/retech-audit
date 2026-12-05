$ErrorActionPreference = "Stop"
$branch = (git config --local --get workflow.branch).Trim()
$current = (git branch --show-current).Trim()

if ($current -ne $branch) { throw "Sai nhanh! Hien tai la '$current'." }
if (!(git status --porcelain)) { throw "Khong co thay doi nao de commit." }

git status --short
$msg = Read-Host "`nNhap ten commit"
if ([string]::IsNullOrWhiteSpace($msg)) { throw "Ten commit khong duoc de trong." }

git add -A
git commit -m $msg
git push -u origin $branch
Write-Host "`n[OK] Da push len GitHub! Tao PR tai: https://github.com/wuan69/retech-audit/compare/main...$branch" -ForegroundColor Green