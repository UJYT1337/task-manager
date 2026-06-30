# Деплой таск-менеджера на VPS (Windows PowerShell).
# НЕ перезаписывает на сервере: tasks.db, .env, email_config.py, uploads пользователей.
#
# Использование:
#   .\deploy.bat
#   powershell -ExecutionPolicy Bypass -File .\deploy.ps1
#
# Нужен OpenSSH (ssh/scp). rsync опционален (быстрее).

param(
    [string]$Server = '',
    [string]$User = '',
    [string]$RemotePath = ''
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = $PSScriptRoot

$configFile = Join-Path $ProjectRoot 'deploy.config.ps1'
$DeployConfig = @{}
if (Test-Path $configFile) {
    . $configFile
    if (-not $Server -and $DeployConfig.Server) { $Server = $DeployConfig.Server }
    if (-not $User -and $DeployConfig.User) { $User = $DeployConfig.User }
    if (-not $RemotePath -and $DeployConfig.RemotePath) { $RemotePath = $DeployConfig.RemotePath }
}
if (-not $Server) {
    Write-Error "Set Server in deploy.config.ps1 (copy from deploy.config.example.ps1) or pass -Server."
    exit 1
}
if (-not $User) { $User = 'root' }
if (-not $RemotePath) { $RemotePath = '/opt/task-manager' }

$SshKeyPath = ''
if ($DeployConfig.SshKeyPath) { $SshKeyPath = $DeployConfig.SshKeyPath }

$Remote = "${User}@${Server}"
$RemotePathTrim = $RemotePath.TrimEnd('/')
$SshOpts = @('-o', 'ServerAliveInterval=30', '-o', 'ServerAliveCountMax=10', '-o', 'ConnectTimeout=60')
if ($SshKeyPath -and (Test-Path $SshKeyPath)) {
    $SshOpts = @('-i', $SshKeyPath, '-o', 'BatchMode=yes') + $SshOpts
}

function Get-RemoteSetupCmd {
    return @(
        "sed -i 's/\r$//' '$RemotePathTrim/deploy-remote.sh' 2>/dev/null || true",
        "DEPLOY_PATH='$RemotePathTrim' SERVER='$Server' bash '$RemotePathTrim/deploy-remote.sh'"
    ) -join ' && '
}

function Invoke-Ssh {
    param([string]$Command)
    & ssh @SshOpts $Remote $Command | Out-Host
    if ($null -ne $LASTEXITCODE) {
        return [int]$LASTEXITCODE
    }
    return 0
}

function Invoke-Scp {
    param([string]$LocalPath, [string]$RemotePath)
    & scp @SshOpts $LocalPath $RemotePath | Out-Host
    if ($null -ne $LASTEXITCODE) {
        return [int]$LASTEXITCODE
    }
    return 0
}

function Invoke-WithRetry {
    param(
        [scriptblock]$Action,
        [string]$Label,
        [int]$MaxAttempts = 3
    )
    for ($i = 1; $i -le $MaxAttempts; $i++) {
        if ($i -gt 1) {
            Write-Host "    $Label failed, retry $i/$MaxAttempts in 8 sec..." -ForegroundColor Yellow
            Start-Sleep -Seconds 8
        }
        $code = & $Action
        if ($code -eq 0) { return 0 }
    }
    return $code
}

function Invoke-RemoteSetup {
    Write-Host '    (if requirements unchanged, pip is skipped - usually ~10 sec)' -ForegroundColor DarkGray
    $cmd = Get-RemoteSetupCmd
    $attempts = 0
    while ($attempts -lt 2) {
        $attempts++
        $code = Invoke-Ssh -Command $cmd
        if ($code -eq 0) { return }
        if ($attempts -lt 2) {
            Write-Host '    SSH failed, retry in 5 sec...' -ForegroundColor Yellow
            Start-Sleep -Seconds 5
        } else {
            throw "Remote setup failed with exit code $code"
        }
    }
}

$TarExcludes = @(
    '--exclude=tasks.db',
    '--exclude=venv',
    '--exclude=.env',
    '--exclude=email_config.py',
    '--exclude=__pycache__',
    '--exclude=*.pyc',
    '--exclude=.git',
    '--exclude=.cursor',
    '--exclude=deploy.config.ps1',
    '--exclude=static/uploads/chat/*',
    '--exclude=static/uploads/avatars/*',
    '--exclude=static/uploads/backgrounds/*'
)

Write-Host "==> Deploy to ${Remote}:${RemotePathTrim}" -ForegroundColor Cyan
Write-Host "    (tasks.db, .env, email_config.py, uploads on server are kept)" -ForegroundColor DarkGray

function Find-Rsync {
    $candidates = @(
        (Join-Path $env:ProgramFiles 'Git\usr\bin\rsync.exe'),
        (Join-Path ${env:ProgramFiles(x86)} 'Git\usr\bin\rsync.exe'),
        'rsync'
    )
    foreach ($c in $candidates) {
        if (Get-Command $c -ErrorAction SilentlyContinue) {
            return (Get-Command $c).Source
        }
    }
    return $null
}

function Sync-WithRsync {
    param([string]$RsyncPath)

    $localPath = $ProjectRoot
    $cygpath = Join-Path (Split-Path $RsyncPath) 'cygpath.exe'
    if (Test-Path $cygpath) {
        $localPath = & $cygpath -u $ProjectRoot
    }

    $args = @(
        '-avz', '--no-perms', '--omit-dir-times'
    ) + $TarExcludes + @(
        "$localPath/",
        "${Remote}:${RemotePathTrim}/"
    )
    & $RsyncPath @args
    if ($LASTEXITCODE -ne 0) {
        throw "rsync failed with exit code $LASTEXITCODE"
    }
}

function Sync-WithTarScp {
    if (-not (Get-Command tar -ErrorAction SilentlyContinue)) {
        throw "Need tar (Windows 10+) or Git for Windows (rsync). Install OpenSSH Client in Windows optional features."
    }
    if (-not (Get-Command scp -ErrorAction SilentlyContinue)) {
        throw "scp not found. Enable OpenSSH Client: Settings -> Optional features -> OpenSSH Client"
    }

    $archive = Join-Path $env:TEMP 'task-manager-deploy.tgz'
    if (Test-Path $archive) { Remove-Item $archive -Force }

    Write-Host "==> Packing archive (tar)..." -ForegroundColor Cyan
    Push-Location $ProjectRoot
    try {
        & tar -czf $archive @TarExcludes .
        if ($LASTEXITCODE -ne 0) {
            throw "tar failed with exit code $LASTEXITCODE"
        }
    }
    finally {
        Pop-Location
    }

    $remoteArchive = '/tmp/task-manager-deploy.tgz'
    Write-Host "==> Uploading archive (scp)..." -ForegroundColor Cyan
    $scpCode = Invoke-WithRetry -Label 'scp' -Action {
        Invoke-Scp -LocalPath $archive -RemotePath "${Remote}:${remoteArchive}"
    }
    if ($scpCode -ne 0) {
        throw "scp failed after retries (exit $scpCode). Server may be down or SSH blocked - wait and try again."
    }

    Write-Host '==> Extracting and restarting on server...' -ForegroundColor Cyan
    $extractCmd = "mkdir -p '$RemotePathTrim' && cd '$RemotePathTrim' && tar -xzf '$remoteArchive' && rm -f '$remoteArchive'"
    $fullCmd = "$extractCmd && $(Get-RemoteSetupCmd)"
    Write-Host '    (if requirements unchanged, pip is skipped - usually ~10 sec)' -ForegroundColor DarkGray
    $code = Invoke-WithRetry -Label 'ssh' -Action {
        Invoke-Ssh -Command $fullCmd
    }
    if ($code -ne 0) {
        throw "remote deploy failed with exit code $code (files uploaded; retry or run deploy-remote.sh on server)"
    }

    Remove-Item $archive -Force -ErrorAction SilentlyContinue
}

$rsync = Find-Rsync
if ($rsync) {
    Write-Host "==> Uploading files (rsync)..." -ForegroundColor Cyan
    Sync-WithRsync -RsyncPath $rsync
}
else {
    Write-Host "==> rsync not found, using tar + scp..." -ForegroundColor Yellow
    Sync-WithTarScp
    # extract + restart already done in one SSH session
    Write-Host ""
    Write-Host "Done! Open: http://${Server}/" -ForegroundColor Green
    exit 0
}

Write-Host '==> Installing deps and restarting on server...' -ForegroundColor Cyan
Invoke-RemoteSetup

Write-Host ""
Write-Host "Done! Open: http://${Server}/" -ForegroundColor Green
