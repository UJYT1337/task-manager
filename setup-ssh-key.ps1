# One-time setup: SSH key so deploy does not ask for password every time.
# You will enter the server password ONCE at the end.

$ErrorActionPreference = 'Stop'
$ProjectRoot = $PSScriptRoot

$configFile = Join-Path $ProjectRoot 'deploy.config.ps1'
$Server = ''
$User = 'root'
if (Test-Path $configFile) {
    . $configFile
    if ($DeployConfig.Server) { $Server = $DeployConfig.Server }
    if ($DeployConfig.User) { $User = $DeployConfig.User }
}
if (-not $Server) {
    Write-Error "Create deploy.config.ps1 from deploy.config.example.ps1 and set Server."
    exit 1
}

$sshDir = Join-Path $env:USERPROFILE '.ssh'
$keyPath = Join-Path $sshDir 'id_ed25519'
$pubPath = "$keyPath.pub"

if (-not (Test-Path $sshDir)) {
    New-Item -ItemType Directory -Path $sshDir | Out-Null
}

if (-not (Test-Path $keyPath)) {
    Write-Host 'Creating SSH key...' -ForegroundColor Cyan
    ssh-keygen -t ed25519 -f $keyPath -N '""' -C 'task-manager-deploy'
} else {
    Write-Host "SSH key already exists: $keyPath" -ForegroundColor DarkGray
}

Write-Host ''
Write-Host "Copying key to ${User}@${Server}..." -ForegroundColor Cyan
Write-Host 'Enter the server password ONE last time:' -ForegroundColor Yellow
Write-Host ''

$pub = Get-Content $pubPath -Raw
$remoteCmd = "mkdir -p ~/.ssh && chmod 700 ~/.ssh && echo '$($pub.Trim())' >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
ssh -o StrictHostKeyChecking=accept-new "${User}@${Server}" $remoteCmd

Write-Host ''
Write-Host 'Testing passwordless login...' -ForegroundColor Cyan
ssh -i $keyPath -o BatchMode=yes -o ConnectTimeout=10 "${User}@${Server}" 'echo SSH OK'

if ($LASTEXITCODE -ne 0) {
    Write-Host 'SSH key login failed. Check password and try again.' -ForegroundColor Red
    exit 1
}

Write-Host ''
Write-Host 'Add this line to deploy.config.ps1:' -ForegroundColor Green
Write-Host "    SshKeyPath = '$keyPath'"
Write-Host ''
Write-Host 'Then deploy and auto-deploy will work without password.' -ForegroundColor Green
