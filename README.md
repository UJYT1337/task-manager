# Task Manager

Веб-приложение для задач: личные списки, группы, чат, календарь, Pomodoro, заметки и напоминания по email.

## Возможности

- Регистрация и вход, сброс пароля по почте
- Личные задачи с приоритетом, дедлайном и историей
- Групповые проекты: роли, приглашения, общий чат
- Календарь, Pomodoro-таймер, заметки
- Темы оформления, фон, аватар
- Админ-панель и мультиязычность (RU / EN / UK / DE)

## Быстрый старт (локально)

```bash
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux / macOS

pip install -r requirements.txt
```

1. Скопируйте `.env.example` → `.env` и задайте `SECRET_KEY`, параметры MySQL.
2. Создайте БД: `mysql < scripts/setup_mysql.sql` (или свои настройки).
3. Для email-напоминаний: `email_config.example.py` → `email_config.py`.
4. Запуск:

```bash
python app.py
```

Откройте http://127.0.0.1:5000

## Переменные окружения

См. `.env.example`. Обязательно в production:

- `SECRET_KEY` — длинная случайная строка
- `MYSQL_*` — доступ к базе MySQL

Опционально: `ADMIN_LOGIN`, `VISIT_LOG_LOGIN`, `BAN_CONTACT_TELEGRAM`, SMTP через `.env` или `email_config.py`.

## Деплой

- [DEPLOY_VPS.md](DEPLOY_VPS.md) — VPS + nginx + gunicorn
- [DEPLOY_PYTHONANYWHERE.md](DEPLOY_PYTHONANYWHERE.md) — PythonAnywhere
- [AUTO_DEPLOY.md](AUTO_DEPLOY.md) — автодеплой с ПК (опционально)

Скопируйте `deploy.config.example.ps1` → `deploy.config.ps1` и укажите свой сервер.

## Структура

```
app.py              — Flask-приложение
database.py         — схема и запросы MySQL
templates/          — HTML-шаблоны
static/             — CSS, JS, изображения
scripts/            — миграция SQLite→MySQL, утилиты
```

## Безопасность

**Не коммитьте** в git:

- `.env`
- `email_config.py`
- `deploy.config.ps1` / `deploy.config.sh`
- `tasks.db` и пользовательские загрузки

Все эти файлы уже в `.gitignore`.

## Лицензия

MIT (или укажите свою при публикации на GitHub).
