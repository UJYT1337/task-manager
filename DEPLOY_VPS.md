# Деплой на VPS (Linux)

Пример для сервера **your.server.ip**. Подключайтесь со своего ПК.

## 1. Подключение по SSH

```bash
ssh root@your.server.ip
```

(или `ssh ваш_логин@your.server.ip`, если не root)

## 2. Подготовка сервера (Ubuntu/Debian)

```bash
apt update && apt upgrade -y
apt install -y python3 python3-venv python3-pip nginx rsync mysql-server
```

## 3. Загрузка проекта с ПК

**На Windows** (PowerShell), из папки `Desktop`:

```powershell
scp -r "task manager" root@your.server.ip:/opt/task-manager
```

Или через Git на сервере:

```bash
mkdir -p /opt/task-manager
cd /opt/task-manager
git clone ВАШ_РЕПОЗИТОРИЙ .
```

## 4. Окружение и зависимости (на сервере)

```bash
cd /opt/task-manager
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp email_config.example.py email_config.py
nano email_config.py
```

Сгенерируйте секретный ключ:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Создайте файл окружения:

```bash
nano /opt/task-manager/.env
```

```
SECRET_KEY=ваш-сгенерированный-ключ
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=taskmanager
MYSQL_PASSWORD=ваш-пароль-mysql
MYSQL_DATABASE=taskmanager
BEHIND_PROXY=1
USE_HTTPS=0
```

### MySQL (один раз на сервере)

```bash
mysql -u root -p < /opt/task-manager/scripts/setup_mysql.sql
# Отредактируйте пароль в setup_mysql.sql или создайте пользователя вручную
nano /opt/task-manager/.env   # MYSQL_PASSWORD = тот же пароль
```

Если на сервере уже есть данные в `tasks.db` (старая SQLite-база):

```bash
cd /opt/task-manager
source venv/bin/activate
python scripts/migrate_sqlite_to_mysql.py
```

`BEHIND_PROXY=1` — приложение доверяет заголовкам nginx (`X-Forwarded-Proto`).  
`USE_HTTPS=1` — включите **после** настройки SSL (secure cookie, HSTS).

## 5. Gunicorn (systemd)

```bash
nano /etc/systemd/system/task-manager.service
```

```ini
[Unit]
Description=Task Manager
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/opt/task-manager
EnvironmentFile=/opt/task-manager/.env
ExecStart=/opt/task-manager/venv/bin/gunicorn -w 2 -b 127.0.0.1:8000 --timeout 120 wsgi:application
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
chown -R www-data:www-data /opt/task-manager
systemctl daemon-reload
systemctl enable task-manager
systemctl start task-manager
systemctl status task-manager
```

## 6. Nginx

```bash
nano /etc/nginx/sites-available/task-manager
```

```nginx
server {
    listen 80;
    server_name your.server.ip;

    client_max_body_size 6M;

    location /static/ {
        alias /opt/task-manager/static/;
        expires 7d;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```bash
ln -sf /etc/nginx/sites-available/task-manager /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx
```

Откройте в браузере: **http://your.server.ip**

## 7. HTTPS (обязательно для продакшена)

Без HTTPS пароли и cookie передаются открытым текстом. Нужен **домен**, указывающий на IP сервера.

```bash
apt install -y certbot python3-certbot-nginx
certbot --nginx -d ваш-домен.ru
```

После успешной выдачи сертификата:

```bash
nano /opt/task-manager/.env
```

Установите:

```
USE_HTTPS=1
```

```bash
systemctl restart task-manager
```

Certbot сам настроит редирект HTTP → HTTPS. Сертификат продлевается автоматически (`certbot renew`).

## 8. SSH-ключ (вместо пароля root)

**На Windows (PowerShell):**

```powershell
ssh-keygen -t ed25519 -C "task-manager"
type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh root@your.server.ip "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys"
```

Дальше деплой и вход без пароля. Рекомендуется **сменить пароль root** и отключить вход по паролю в `/etc/ssh/sshd_config` (`PasswordAuthentication no`) после проверки ключа.

## 9. Защита в приложении

Уже включено в коде:

| Мера | Описание |
|------|----------|
| CSRF | Токен во всех POST-формах и fetch-запросах |
| Rate limit | Логин: 10 попыток / 15 мин, сброс пароля: 5 / час |
| Пароли | Минимум 8 символов, хеш PBKDF2/scrypt |
| Сессия | HttpOnly cookie, Secure при `USE_HTTPS=1` |
| Заголовки | X-Frame-Options, nosniff, HSTS при HTTPS |
| Open redirect | Блокировка внешних URL после логина |

## 10. Файрвол

```bash
ufw allow OpenSSH
ufw allow 'Nginx Full'
ufw enable
```

## Обновление после изменений

**Быстро с Windows** (из папки проекта):

```powershell
.\deploy.ps1
```

Скрипт **не перезаписывает** на сервере: `tasks.db`, `.env`, `email_config.py`, аватары/фото в `static/uploads/`.  
Настройки сервера — файл `deploy.config.ps1` (образец: `deploy.config.example.ps1`).  
Нужны: [Git for Windows](https://git-scm.com/) (rsync) и OpenSSH (`ssh`/`scp`).

**Автодеплой после правок** (без ручного `deploy.bat` каждый раз): см. [AUTO_DEPLOY.md](AUTO_DEPLOY.md).

Вручную на сервере после заливки файлов:

```bash
cd /opt/task-manager
source venv/bin/activate
pip install -r requirements.txt
systemctl restart task-manager
```

## Проверка логов

```bash
journalctl -u task-manager -f
tail -f /var/log/nginx/error.log
```
