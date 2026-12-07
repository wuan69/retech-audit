$inputBranch = Read-Host "Nhap ten nhanh muon lam viec (vi du: feat/ai-engine)"
if ([string]::IsNullOrWhiteSpace($inputBranch)) {
    Write-Host "[LOI] Ten nhanh khong duoc de trong!" -ForegroundColor Red
    exit 1
}

$branch = $inputBranch.Trim()
git config --local workflow.branch "$branch"

git show-ref --verify --quiet "refs/heads/$branch"
if ($LASTEXITCODE -eq 0) {
    git switch $branch
} else {
    git switch -c $branch
}

Write-Host "`n[OK] Da cau hinh va chuyen sang nhanh: $branch" -ForegroundColor Green