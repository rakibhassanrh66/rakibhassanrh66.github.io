# Runs the whole system on this PC: website, admin panel and background worker.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$py = "$PSScriptRoot\server\.venv\Scripts\python.exe"
if (-not (Test-Path node_modules)) { npm ci }
if (-not (Test-Path $py)) { python -m venv server\.venv }
& $py -m pip install -q --disable-pip-version-check -r server\requirements.txt
$env:DEBUG = '1'
Set-Location server
& $py manage.py migrate --noinput -v 0
& $py manage.py seed_content
$owner = & $py manage.py shell -v 0 -c "from django.contrib.auth.models import User; print(User.objects.filter(is_superuser=True).count())"
if ("$owner".Trim() -eq '0') { Write-Host "`nCreate your admin login (password: 14 characters or more, it stays hidden while you type)"; & $py manage.py createsuperuser }
$jobs = @(
  Start-Process $py 'manage.py runserver 8000 --noreload' -PassThru -WindowStyle Minimized
  Start-Process $py 'manage.py worker' -PassThru -WindowStyle Minimized
)
Set-Location ..
Write-Host "`nWebsite: http://localhost:5199`nPanel:   http://localhost:8000/panel/`nPress Ctrl+C to stop everything.`n"
try { npx vite --port 5199 --strictPort } finally { $jobs | Stop-Process -ErrorAction SilentlyContinue }
