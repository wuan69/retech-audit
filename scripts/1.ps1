$ErrorActionPreference = "Stop"
$branch = (git config --local --get workflow.branch).Trim()
if (!$branch) { throw "Chua cau hinh nhanh. Chay: git config --local workflow.branch 'ten-nhanh'" }
if (git status --porcelain) { throw "Con code chua commit! Hay chay .\scripts\3.ps1 truoc." }

git fetch origin
git switch main
git pull --ff-only origin main

git show-ref --verify --quiet "refs/heads/$branch"
if ($LASTEXITCODE -eq 0) { git switch $branch } else { git switch -c $branch }

git merge main
Write-Host "`n[OK] Da dong bo xong! Ban dang o nhanh: $branch" -ForegroundColor Green