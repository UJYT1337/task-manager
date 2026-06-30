# Debounced background deploy. Safe to call many times in a row.
param(
    [int]$DebounceSeconds = 12
)

$ErrorActionPreference = 'SilentlyContinue'
$ProjectRoot = Split-Path $PSScriptRoot -Parent
$StateDir = Join-Path $env:LOCALAPPDATA 'task-manager-autodeploy'
if (-not (Test-Path $StateDir)) {
    New-Item -ItemType Directory -Path $StateDir | Out-Null
}

$configFile = Join-Path $ProjectRoot 'deploy.config.ps1'
$DeployConfig = @{}
if (Test-Path $configFile) {
    . $configFile
    if ($DeployConfig.AutoDeployDebounceSeconds) {
        $DebounceSeconds = [int]$DeployConfig.AutoDeployDebounceSeconds
    }
}

$PendingFile = Join-Path $StateDir 'pending.txt'
$LockFile = Join-Path $StateDir 'worker.lock'
$LogFile = Join-Path $StateDir 'deploy.log'
$WorkerPath = Join-Path $StateDir 'worker.ps1'

(Get-Date).ToString('o') | Set-Content -Path $PendingFile -Encoding UTF8

if (Test-Path $LockFile) {
    $started = (Get-Content $LockFile -Raw).Trim()
    $lockTime = [datetime]::MinValue
    if ([datetime]::TryParse($started, [ref]$lockTime)) {
        if (((Get-Date) - $lockTime).TotalMinutes -lt 20) {
            exit 0
        }
    }
}

$worker = @"
`$ErrorActionPreference = 'Continue'
`$PendingFile = '$PendingFile'
`$LockFile = '$LockFile'
`$LogFile = '$LogFile'
`$ProjectRoot = '$ProjectRoot'
`$DebounceSeconds = $DebounceSeconds

(Get-Date).ToString('o') | Set-Content -Path `$LockFile -Encoding UTF8

function Write-Log(`$msg) {
    `$line = '{0} {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), `$msg
    Add-Content -Path `$LogFile -Value `$line -Encoding UTF8
}

try {
    while (`$true) {
        Start-Sleep -Seconds `$DebounceSeconds
        if (-not (Test-Path `$PendingFile)) { break }
        Remove-Item `$PendingFile -Force -ErrorAction SilentlyContinue
        Write-Log 'Auto-deploy started...'
        `$deployScript = Join-Path `$ProjectRoot 'deploy.ps1'
        & powershell -NoProfile -ExecutionPolicy Bypass -File `$deployScript *>> `$LogFile
        if (`$LASTEXITCODE -eq 0) {
            Write-Log 'Auto-deploy OK'
        } else {
            Write-Log "Auto-deploy FAILED (exit `$LASTEXITCODE). See `$LogFile"
        }
        if (-not (Test-Path `$PendingFile)) { break }
        Write-Log 'New changes queued, waiting...'
    }
} finally {
    Remove-Item `$LockFile -Force -ErrorAction SilentlyContinue
}
"@

Set-Content -Path $WorkerPath -Value $worker -Encoding UTF8

Start-Process powershell -ArgumentList @(
    '-NoProfile',
    '-ExecutionPolicy', 'Bypass',
    '-WindowStyle', 'Hidden',
    '-File', $WorkerPath
) -WindowStyle Hidden

exit 0
