# Watches project files and auto-deploys after changes (debounced).
# Run once and leave the window open:  .\watch-deploy.bat

$ErrorActionPreference = 'Stop'
$ProjectRoot = $PSScriptRoot
$TriggerScript = Join-Path $ProjectRoot 'scripts\trigger-deploy.ps1'

$ExcludePattern = '(\\\.git\\|\\venv\\|\\__pycache__\\|\\\.cursor\\|tasks\.db$|\\.pyc$|\\static\\uploads\\)'

Write-Host 'Auto-deploy watcher started.' -ForegroundColor Cyan
Write-Host "Project: $ProjectRoot" -ForegroundColor DarkGray
Write-Host 'Press Ctrl+C to stop.' -ForegroundColor DarkGray
Write-Host ''

function Invoke-DeployTrigger {
    & powershell -NoProfile -ExecutionPolicy Bypass -File $TriggerScript | Out-Null
}

$watcher = New-Object System.IO.FileSystemWatcher
$watcher.Path = $ProjectRoot
$watcher.IncludeSubdirectories = $true
$watcher.EnableRaisingEvents = $true
$watcher.NotifyFilter = [IO.NotifyFilters]'FileName, LastWrite, CreationTime'

$action = {
    $path = $Event.SourceEventArgs.FullPath
    if ($path -match $using:ExcludePattern) { return }
    $name = Split-Path $path -Leaf
    if ($name -match '^(deploy\.log|worker\.lock|pending\.txt)$') { return }
    Write-Host "[$(Get-Date -Format 'HH:mm:ss')] Change: $name -> deploy queued" -ForegroundColor Yellow
    Invoke-DeployTrigger
}

Register-ObjectEvent -InputObject $watcher -EventName Changed -Action $action | Out-Null
Register-ObjectEvent -InputObject $watcher -EventName Created -Action $action | Out-Null
Register-ObjectEvent -InputObject $watcher -EventName Renamed -Action $action | Out-Null
Register-ObjectEvent -InputObject $watcher -EventName Deleted -Action $action | Out-Null

try {
    while ($true) { Start-Sleep -Seconds 1 }
}
finally {
    $watcher.EnableRaisingEvents = $false
    $watcher.Dispose()
}
