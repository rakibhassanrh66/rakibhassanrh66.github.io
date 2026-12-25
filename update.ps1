# Updates everything with one command:  .\update.ps1 "What changed"
# GitHub (and the two mirror sites), rakib.srown.com on Cloudflare, the server, and a backup on this PC.
# Needs once: cf auth login, instabox login (or INSTABOX_API_KEY), and edge\.account.txt with the Cloudflare account ID.
param([string]$Message = "Update site", [string]$Box = "deadbratcloude", [string]$Backups = "$HOME\Documents\portfolio-backups")
$ErrorActionPreference = 'Stop'; Set-Location $PSScriptRoot
function Step($name, $do) { Write-Host "`n== $name" -ForegroundColor Cyan; & $do; if ($LASTEXITCODE) { throw "$name failed" } }
Step 'Check and build' { npx tsc --noEmit; if (-not $LASTEXITCODE) { npx vite build --logLevel warn } }
Step 'Look for keys that must stay private' {
  git add -A
  $found = git diff --cached -U0 -- . ':(exclude)update.ps1' | Select-String -Pattern '^\+.*(ibk_[a-z0-9]{20}|ibssh_[a-z0-9]{10}|\d{9,10}:[A-Za-z0-9_-]{35}|re_[A-Za-z0-9_]{20}|PRIVATE KEY-)'
  if ($found) { throw 'A private key is in the files. Nothing was published.' }; $global:LASTEXITCODE = 0 }
Step 'GitHub' {
  git diff --cached --quiet
  if ($LASTEXITCODE) { git -c user.name=rakibhassanrh66 -c user.email=rakibhassan.rh66@gmail.com commit -q -m $Message; if ($LASTEXITCODE) { throw 'Commit failed' } }
  git push -q origin HEAD:main }
Step 'Cloudflare' { $env:CLOUDFLARE_ACCOUNT_ID = (Get-Content edge\.account.txt).Trim(); Push-Location edge; try { npx cf deploy --message $Message } finally { Pop-Location } }
$tar = Join-Path $env:TEMP 'portfolio-server.tgz'
Step 'Server' {
  tar -czf $tar --exclude=server/.venv --exclude=server/data --exclude=server/static --exclude=*.sqlite3 --exclude=__pycache__ --exclude=server/deploy/.env* server src/data/content.json
  if ($LASTEXITCODE) { throw 'Packing failed' }
  instabox push $Box $tar /data/home/portfolio.tgz | Out-Null
  instabox exec $Box --timeout 500 -- 'tar -xzf /data/home/portfolio.tgz -C /data/home/portfolio && rm /data/home/portfolio.tgz && bash /data/home/portfolio/server/deploy/deploy.sh 2>&1 | tail -n 3; exit ${PIPESTATUS[0]}' }
Step 'Backup to this PC' {
  New-Item -ItemType Directory -Force $Backups | Out-Null
  instabox exec $Box -- 'cd /data/home/portfolio/server/deploy && docker compose exec -T backup sh -c "PGPASSWORD=\$POSTGRES_PASSWORD pg_dump -U portfolio portfolio | gzip" > /data/home/backup.sql.gz && docker compose cp web:/data /data/home/files >/dev/null 2>&1; tar -czf /data/home/backup.tgz -C /data/home backup.sql.gz files && rm -rf /data/home/files /data/home/backup.sql.gz'
  instabox pull $Box /data/home/backup.tgz (Join-Path $Backups "portfolio-$(Get-Date -Format yyyy-MM-dd-HHmm).tgz") | Out-Null
  Get-ChildItem $Backups -Filter portfolio-*.tgz | Sort-Object Name -Descending | Select-Object -Skip 14 | Remove-Item }
Write-Host "`nDone: https://rakib.srown.com" -ForegroundColor Green
