"""Manual SMTP test — reads settings from email_config.py or env vars."""
from reminders import is_email_configured, get_smtp_settings, send_email

if not is_email_configured():
    raise SystemExit('Configure email_config.py or SMTP_* environment variables first.')

smtp = get_smtp_settings()
ok, err = send_email(smtp['user'], 'Test', 'Тест Task Manager')
if ok:
    print('OK')
else:
    raise SystemExit(err or 'send failed')
