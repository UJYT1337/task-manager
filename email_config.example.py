# Скопируйте этот файл как email_config.py и укажите свои данные SMTP.
# Пароль приложения Gmail: https://myaccount.google.com/apppasswords
# (нужна двухфакторная аутентификация в Google-аккаунте)

SMTP_HOST = 'smtp.gmail.com'
SMTP_PORT = 587  # если не работает — попробуйте 587
SMTP_USER = 'you@gmail.com'
SMTP_PASSWORD = 'your-app-password-here'  # без пробелов: abcdefgh...
SMTP_FROM = 'you@gmail.com'
