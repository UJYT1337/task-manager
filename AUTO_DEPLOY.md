# Автодеплой

После правок код сам уходит на сервер — без `deploy.bat` каждый раз.

## 1. Один раз: SSH без пароля

Иначе каждый деплой будет спрашивать пароль root.

```powershell
cd "C:\path\to\task-manager"
powershell -ExecutionPolicy Bypass -File .\setup-ssh-key.ps1
```

Пароль сервера вводится **один раз**. Потом в `deploy.config.ps1` добавьте:

```powershell
$DeployConfig = @{
    Server     = 'your.server.ip'
    User       = 'root'
    RemotePath = '/opt/task-manager'
    SshKeyPath = "$env:USERPROFILE\.ssh\id_ed25519"
    AutoDeployDebounceSeconds = 12
}
```

Проверка: `.\deploy.bat` — пароль не должен спрашивать.

## 2. Автодеплой из Cursor (после работы агента)

Локально можно настроить `.cursor/hooks.json`: когда агент **закончил** задачу, через ~12 секунд запускается деплой.

Папка `.cursor/` не попадает в git — настройте её у себя на машине.

## 3. Автодеплой при ручном редактировании

Запустите один раз и не закрывайте окно:

```powershell
.\watch-deploy.bat
```

Любое сохранение файла в проекте → деплой через 12 секунд (если за это время были ещё правки — один деплой на все).

## Лог

`%LOCALAPPDATA%\task-manager-autodeploy\deploy.log`

## Риски

- На сервер уходит **каждая** завершённая сессия агента / каждое сохранение (с задержкой).
- Ошибочный код тоже задеплоится — откатывайте через git или бэкап.
- `tasks.db`, `.env`, `email_config.py` на сервере **не перезаписываются** (как при ручном деплое).

## Отключить

- Cursor: удалите или очистите `.cursor/hooks.json`
- Watcher: закройте окно `watch-deploy.bat` (Ctrl+C)
