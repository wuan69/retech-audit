# $rawBranch = git config --local --get workflow.branch
# if ([string]::IsNullOrWhiteSpace($rawBranch)) {
#     Write-Host "[LOI] Chua cau hinh nhanh. Hay chay .\scripts\1.ps1 truoc!" -ForegroundColor Red
#     exit 1
# }
# $branch = $rawBranch.Trim()

# if (git status --porcelain) {
#     Write-Host "[LOI] Con code chua commit! Hay chay .\scripts\3.ps1 truoc." -ForegroundColor Red
#     exit 1
# }

# git fetch origin
# git switch main
# git pull --ff-only origin main
# if ($LASTEXITCODE -ne 0) {
#     Write-Host "[LOI] Khong the pull nhanh main. Kiem tra lai ket noi mang." -ForegroundColor Red
#     exit 1
# }

# git show-ref --verify --quiet "refs/heads/$branch"
# if ($LASTEXITCODE -eq 0) {
#     git switch $branch
# } else {
#     git switch -c $branch
# }

# git merge main
# if ($LASTEXITCODE -ne 0) {
#     Write-Host "[CANH BAO] Co xung dot code (conflict) khi merge main! Hay mo VS Code de xu ly." -ForegroundColor Yellow
#     exit 1
# }

# Write-Host "`n[OK] Da dong bo xong! Ban dang o nhanh: $branch" -ForegroundColor Green
$rawBranch = git config --local --get workflow.branch
if ([string]::IsNullOrWhiteSpace($rawBranch)) {
    Write-Host "[LOI] Chua cau hinh nhanh. Hay chay .\scripts\1.ps1 truoc!" -ForegroundColor Red
    exit 1
}
$branch = $rawBranch.Trim()

if (git status --porcelain) {
    Write-Host "[LOI] Con code chua commit! Hay chay .\scripts\3.ps1 truoc." -ForegroundColor Red
    exit 1
}

git fetch origin
git switch secondary
if ($LASTEXITCODE -ne 0) {
    git switch -c secondary --track origin/secondary
}
git pull --ff-only origin secondary
if ($LASTEXITCODE -ne 0) {
    Write-Host "[LOI] Khong the pull nhanh secondary. Kiem tra lai ket noi mang hoac conflict." -ForegroundColor Red
    exit 1
}

git show-ref --verify --quiet "refs/heads/$branch"
if ($LASTEXITCODE -eq 0) {
    git switch $branch
} else {
    git switch -c $branch secondary
}

git merge secondary
if ($LASTEXITCODE -ne 0) {
    Write-Host "[CANH BAO] Co xung dot code (conflict) khi merge secondary! Hay mo VS Code de xu ly." -ForegroundColor Yellow
    exit 1
}

Write-Host "`n[OK] Da dong bo xong tu secondary! Ban dang o nhanh: $branch" -ForegroundColor Green