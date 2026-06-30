$DeployConfig = @{
    Server     = 'your.server.ip'
    User       = 'root'
    RemotePath = '/opt/task-manager'

    # After setup-ssh-key.ps1 — deploy without password:
    # SshKeyPath = "$env:USERPROFILE\.ssh\id_ed25519"

    # AutoDeployDebounceSeconds = 12
}
