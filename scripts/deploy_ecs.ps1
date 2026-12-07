<#
.SYNOPSIS
    One-command clean deployment of baijiaan-agent to the Aliyun ECS server.
.EXAMPLE
    .\scripts\deploy_ecs.ps1 -ServerHost "47.110.151.209" -KeyPath "$HOME\.ssh\baijiaan_ecs"
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$ServerHost,
    [string]$ServerUser = "root",
    [string]$KeyPath = "$HOME\.ssh\baijiaan_ecs",
    [string]$RemoteDir = "/opt/baijiaan-agent",
    [switch]$SyncEnv
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Archive = Join-Path $env:TEMP "baijiaan-deploy.tar.gz"

Write-Host "[1/4] Packaging clean source archive..." -ForegroundColor Cyan
uv run --project $RepoRoot python -c @"
import pathlib, tarfile
root = pathlib.Path(r'$RepoRoot')
out = pathlib.Path(r'$Archive')
include_files = ['pyproject.toml', 'uv.lock', 'README.md', 'docs/api_contract_v1.md', 'scripts/smoke_test_backend.py']
with tarfile.open(out, 'w:gz') as tf:
    for rel in include_files:
        p = root / rel
        if p.exists():
            tf.add(p, arcname=rel)
    for folder in ('src', 'frontend'):
        fdir = root / folder
        if fdir.exists():
            for p in fdir.rglob('*'):
                if p.is_file() and '__pycache__' not in p.parts and 'node_modules' not in p.parts and p.suffix != '.pyc':
                    tf.add(p, arcname=str(p.relative_to(root)).replace('\\', '/'))
print('Archive ready:', out.stat().st_size, 'bytes')
"@

Write-Host "[2/4] Uploading archive to $ServerUser@$ServerHost..." -ForegroundColor Cyan
scp -i $KeyPath $Archive "${ServerUser}@${ServerHost}:/tmp/baijiaan-deploy.tar.gz"
if ($LASTEXITCODE -ne 0) { throw "scp archive failed" }

if ($SyncEnv) {
    Write-Host "[2.5/4] Syncing .env securely (chmod 600)..." -ForegroundColor Cyan
    scp -i $KeyPath (Join-Path $RepoRoot ".env") "${ServerUser}@${ServerHost}:${RemoteDir}/.env"
    if ($LASTEXITCODE -ne 0) { throw "scp .env failed" }
}

Write-Host "[3/4] Extracting, syncing deps, and restarting systemd service..." -ForegroundColor Cyan
$remoteScript = @"
set -e
mkdir -p $RemoteDir/data $RemoteDir/logs
tar -xzf /tmp/baijiaan-deploy.tar.gz -C $RemoteDir
rm -f /tmp/baijiaan-deploy.tar.gz
if [ -f $RemoteDir/.env ]; then
  sed -i 's/\r$//' $RemoteDir/.env
  chmod 600 $RemoteDir/.env
fi
cd $RemoteDir
if [ ! -x .venv/bin/python ]; then /root/.local/bin/uv venv .venv --python 3.12; fi
/root/.local/bin/uv pip install --python .venv/bin/python --index-url http://mirrors.cloud.aliyuncs.com/pypi/simple/ --allow-insecure-host mirrors.cloud.aliyuncs.com -e . "openjiuwen==0.1.21"
systemctl restart baijiaan
sleep 2
systemctl is-active baijiaan
"@
$remoteScript | ssh -i $KeyPath "${ServerUser}@${ServerHost}" "bash -s"
if ($LASTEXITCODE -ne 0) { throw "remote deploy failed" }

Write-Host "[4/4] Verifying public /health endpoint..." -ForegroundColor Green
Invoke-RestMethod -Uri "http://${ServerHost}:8000/health" | ConvertTo-Json -Compress
Remove-Item -Force $Archive -ErrorAction SilentlyContinue
