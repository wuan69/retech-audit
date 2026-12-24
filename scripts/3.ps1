# $rawBranch = git config --local --get workflow.branch
# if ([string]::IsNullOrWhiteSpace($rawBranch)) {
#     Write-Host "[LOI] Chua cau hinh nhanh. Hay chay .\scripts\1.ps1 truoc!" -ForegroundColor Red
#     exit 1
# }
# $branch = $rawBranch.Trim()
# $current = (git branch --show-current).Trim()

# if ($current -ne $branch) {
#     Write-Host "[LOI] Sai nhanh! Hien tai la '$current', nhanh cau hinh la '$branch'." -ForegroundColor Red
#     exit 1
# }

# if (-not (git status --porcelain)) {
#     Write-Host "[THONG BAO] Khong co thay doi nao de commit." -ForegroundColor Yellow
#     exit 0
# }

# git status --short
# $msg = Read-Host "`nNhap ten commit"
# if ([string]::IsNullOrWhiteSpace($msg)) {
#     Write-Host "[LOI] Ten commit khong duoc de trong." -ForegroundColor Red
#     exit 1
# }

# git add -A
# git commit -m "$msg"
# if ($LASTEXITCODE -ne 0) { exit 1 }

# git push -u origin $branch
# if ($LASTEXITCODE -ne 0) { exit 1 }

# Write-Host "`n[OK] Da push len GitHub! Tao PR tai: https://github.com/wuan69/retech-audit/compare/main...$branch" -ForegroundColor Green

$rawBranch = git config --local --get workflow.branch
if ([string]::IsNullOrWhiteSpace($rawBranch)) {
    Write-Host "[LOI] Chua cau hinh nhanh. Hay chay .\scripts\1.ps1 truoc!" -ForegroundColor Red
    exit 1
}
$branch = $rawBranch.Trim()
$current = (git branch --show-current).Trim()

if ($current -ne $branch) {
    Write-Host "[LOI] Sai nhanh! Hien tai la '$current', nhanh cau hinh la '$branch'." -ForegroundColor Red
    exit 1
}

if ($branch -eq "main" -or $branch -eq "secondary") {
    Write-Host "[LOI] Khong push truc tiep len '$branch'. Hay dung nhanh tinh nang." -ForegroundColor Red
    exit 1
}

if (-not (git status --porcelain)) {
    Write-Host "[THONG BAO] Khong co thay doi nao de commit." -ForegroundColor Yellow
    exit 0
}

git status --short
$msg = Read-Host "`nNhap ten commit"
if ([string]::IsNullOrWhiteSpace($msg)) {
    Write-Host "[LOI] Ten commit khong duoc de trong." -ForegroundColor Red
    exit 1
}

git add -A
git commit -m "$msg"
if ($LASTEXITCODE -ne 0) { exit 1 }

git push -u origin $branch
if ($LASTEXITCODE -ne 0) { exit 1 }

Write-Host "`n[OK] Da push len GitHub! Tao PR vao secondary tai: https://github.com/wuan69/retech-audit/compare/secondary...$branch" -ForegroundColor Green