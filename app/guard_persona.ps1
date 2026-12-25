$ErrorActionPreference = 'SilentlyContinue'
$root = Split-Path -Parent $PSScriptRoot
$app  = Join-Path $root 'app'
$logDir = Join-Path $root 'logs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir 'guard.log'
$py = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $py) { $py = (Get-Command python.exe -ErrorAction SilentlyContinue).Source }
if (-not $py) { return }

function W([string]$m) {
    try { Add-Content -Path $log -Value ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + ' ' + $m) -Encoding UTF8 } catch {}
}

W '--- guard tick ---'

# 1) shadow_runner（脚本内部有单实例锁）
$sh = @(Get-CimInstance Win32_Process -Filter "name='python.exe' OR name='pythonw.exe'" | Where-Object { $_.CommandLine -like '*shadow_runner.py*' })
if ($sh.Count -eq 0) {
    Start-Process -FilePath $py -ArgumentList @((Join-Path $app 'shadow_runner.py'), '--mode', 'draft') -WorkingDirectory $app -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir 'shadow_stdout.txt') -RedirectStandardError (Join-Path $logDir 'shadow_stderr.txt')
    W 'shadow missing -> started'
}

# 2) draft_panel（默认仅监听 127.0.0.1:8099）
$pan = Get-NetTCPConnection -LocalPort 8099 -State Listen -ErrorAction SilentlyContinue
if (-not $pan) {
    Start-Process -FilePath $py -ArgumentList @((Join-Path $app 'draft_panel.py')) -WorkingDirectory $app -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir 'panel_local.out') -RedirectStandardError (Join-Path $logDir 'panel_local.err')
    W 'panel missing -> started'
}

W '--- guard done ---'