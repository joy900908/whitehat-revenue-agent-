<#
.SYNOPSIS
  GitHub 저장소 연결 및 첫 자동 배포 스크립트 (월 0원 무인 운영 시작용)
.EXAMPLE
  .\deploy_to_github.ps1 -RepoUrl "https://github.com/YOUR_ID/whitehat-revenue-agent.git"
#>
param(
    [Parameter(Mandatory=$true)]
    [string]$RepoUrl
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".git")) {
    git init -b main
}

$existingRemote = git remote 2>$null
if ($existingRemote -contains "origin") {
    git remote set-url origin $RepoUrl
} else {
    git remote add origin $RepoUrl
}

git add .
git diff --staged --quiet
if ($LASTEXITCODE -ne 0) {
    git commit -m "feat: initial white-hat autonomous revenue curation agent"
}

git push -u origin main

Write-Host ""
Write-Host "==========================================================" -ForegroundColor Green
Write-Host "GitHub 업로드 완료! 이제 2가지만 클릭하면 평생 무인 실행됩니다:" -ForegroundColor Green
Write-Host "1) GitHub 저장소 -> Settings -> Pages -> Branch: main / docs 선택 -> Save" -ForegroundColor Cyan
Write-Host "2) GitHub 저장소 -> Actions 탭 -> 'Daily White-Hat Curation & Web Build' -> Run workflow" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Green
