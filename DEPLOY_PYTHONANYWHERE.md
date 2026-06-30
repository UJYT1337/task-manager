# Деплой на PythonAnywhere (бесплатный тариф)

Пошаговая инструкция для проекта «Таск-менеджер».

> **Важно:** все команды ниже с `cd ~`, `python3.10`, `pip install` выполняются **на сайте pythonanywhere.com**  
> (вкладка **Consoles → Bash** в браузере), **не** в терминале Windows / Git Bash на вашем ПК.  
> Локально проект лежит в `Desktop/task manager` — на сервере папка будет `~/task-manager`.

## 1. Регистрация

1. Откройте [pythonanywhere.com](https://www.pythonanywhere.com) и создайте **Beginner** (бесплатный) аккаунт.
2. Запомните логин — сайт будет по адресу:  
   `https://ВАШ_ЛОГИН.pythonanywhere.com`

## 2. Загрузка кода

### Вариант A — через Git (удобнее)

На вкладке **Consoles** → **Bash**:

```bash
cd ~
git clone https://github.com/ВАШ_РЕПОЗИТОРИЙ.git task-manager
cd task-manager
```

Если репозитория нет — загрузите папку проекта через **Files** (вариант B).

### Вариант B — загрузка архива

1. На ПК заархивируйте папку `task manager` (без `tasks.db`, `email_config.py`, `__pycache__`).
2. На PythonAnywhere: **Files** → `/home/ВАШ_ЛОГИН/` → Upload.
3. В Bash распакуйте, например:

```bash
cd ~
unzip task-manager.zip -d task-manager
```

Имя папки должно быть `task-manager` (или поправьте пути ниже).

## 3. Виртуальное окружение и зависимости

На **PythonAnywhere**: **Consoles** → **$ Bash** (консоль **на сервере**, не на ПК):

```bash
cd ~/task-manager
python3.10 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

Если папки `task-manager` ещё нет — сначала выполните шаг 2 (загрузка кода).

## 4. Секретный ключ

**Web** → ваш сайт → **Environment variables** (или в WSGI):

```
SECRET_KEY=длинная-случайная-строка-минимум-32-символа
```

Сгенерировать можно так (в Bash):

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

## 5. Почта (опционально)

На **бесплатном** тарифе исходящая почта (SMTP) **ограничена**. Уведомления в приложении работают; письма могут не отправляться.

Если есть платный тариф или SMTP разрешён:

```bash
cp email_config.example.py email_config.py
nano email_config.py
```

## 6. WSGI-файл

**Web** → **Add a new web app** → **Manual configuration** → **Python 3.10**.

Откройте WSGI configuration file и **замените содержимое** на:

```python
import sys
import os

project_home = '/home/ВАШ_ЛОГИН/task-manager'
if project_home not in sys.path:
    sys.path.insert(0, project_home)

venv = os.path.join(project_home, 'venv')
for subpath in (
    os.path.join(venv, 'lib/python3.10/site-packages'),
    os.path.join(venv, 'lib/python3.11/site-packages'),
):
    if os.path.isdir(subpath):
        sys.path.insert(0, subpath)
        break

os.environ.setdefault('SECRET_KEY', 'ЗАМЕНИТЕ-НА-СВОЙ-КЛЮЧ')

from wsgi import application
```

Замените `ВАШ_ЛОГИН` на свой логин PythonAnywhere.

## 7. Статические файлы

На той же вкладке **Web** → **Static files**:

| URL           | Directory                                      |
|---------------|------------------------------------------------|
| `/static/`    | `/home/ВАШ_ЛОГИН/task-manager/static`          |

Нажмите **Save**, затем **Reload** (зелёная кнопка).

## 8. Проверка

Откройте `https://ВАШ_ЛОГИН.pythonanywhere.com` — должна появиться страница входа.

Первый пользователь: **Register** на сайте.

## 9. Если что-то не работает

- **Error log** на вкладке **Web** — первая строка для диагностики.
- **Server log** — запросы и print из приложения.
- Убедитесь, что путь к проекту и venv совпадают с реальными.
- База `tasks.db` создаётся автоматически при первом запуске в папке проекта.

## Ограничения бесплатного тарифа

- Поддомен `логин.pythonanywhere.com`, без своего домена.
- Один web app, лимит CPU.
- SMTP наружу часто недоступен — email-напоминания могут не работать.
- Приложение «засыпает» при неактивности; первый заход после паузы может быть медленнее.

## Обновление после изменений

```bash
cd ~/task-manager
source venv/bin/activate
git pull   # или загрузите новые файлы
pip install -r requirements.txt
```

На **Web** → **Reload**.
