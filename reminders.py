import os

import smtplib

import socket

import ssl

from datetime import datetime, timedelta

from email.mime.text import MIMEText



from database import (

    add_notification,

    get_group_member_emails,

    get_group_tasks_for_reminder,

    get_personal_tasks_for_reminder,

    mark_group_task_reminder_sent,

    mark_task_reminder_sent,

)





def parse_deadline(deadline_str):

    if not deadline_str:

        return None

    try:

        return datetime.fromisoformat(deadline_str.replace('Z', ''))

    except ValueError:

        for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'):

            try:

                return datetime.strptime(deadline_str, fmt)

            except ValueError:

                continue

    return None





def should_send_reminder(deadline_str, remind_minutes):

    deadline = parse_deadline(deadline_str)

    if not deadline or not remind_minutes:

        return False

    remind_at = deadline - timedelta(minutes=int(remind_minutes))

    return datetime.now() >= remind_at





def get_smtp_settings():

    """SMTP из email_config.py или переменных окружения."""

    cfg = {

        'host': 'smtp.gmail.com',

        'port': 587,

        'user': '',

        'password': '',

        'from': '',

    }

    try:

        import email_config as local

        cfg['host'] = getattr(local, 'SMTP_HOST', cfg['host'])

        cfg['port'] = int(getattr(local, 'SMTP_PORT', cfg['port']))

        cfg['user'] = getattr(local, 'SMTP_USER', cfg['user'])

        cfg['password'] = getattr(local, 'SMTP_PASSWORD', cfg['password']) or ''

        cfg['from'] = getattr(local, 'SMTP_FROM', cfg['from'])

    except ImportError:

        pass



    cfg['host'] = os.environ.get('SMTP_HOST', cfg['host']).strip()

    cfg['port'] = int(os.environ.get('SMTP_PORT', str(cfg['port'])))

    cfg['user'] = os.environ.get('SMTP_USER', cfg['user']).strip()

    cfg['password'] = os.environ.get('SMTP_PASSWORD', cfg['password']).strip()

    cfg['from'] = os.environ.get('SMTP_FROM', cfg['from']).strip()

    cfg['password'] = cfg['password'].replace(' ', '')

    cfg['from'] = _effective_smtp_from(cfg['from'], cfg['user'])

    return cfg


_PLACEHOLDER_FROM = frozenset({
    'you@gmail.com',
    'your@gmail.com',
    'ваш@gmail.com',
    'ваш@email.com',
})


def _effective_smtp_from(from_addr, user_addr):
    """Реальный адрес отправителя; заглушки из example → SMTP_USER."""
    from_addr = (from_addr or '').strip()
    user_addr = (user_addr or '').strip()
    if not from_addr or from_addr.lower() in _PLACEHOLDER_FROM:
        return user_addr
    return from_addr


_PLACEHOLDER_PASSWORDS = frozenset({
    '',
    'your-app-password-here',
    'change-me',
    'your_app_password',
})





def is_email_configured():

    s = get_smtp_settings()

    pwd = (s['password'] or '').strip().lower()

    return bool(
        s['host']
        and s['user']
        and pwd
        and pwd not in _PLACEHOLDER_PASSWORDS
    )


def format_smtp_error(errors):
    """Короткое сообщение для пользователя (без секретов)."""
    if not errors:
        return ''
    text = ' '.join(errors).lower()
    if 'username and password not accepted' in text or '535' in text:
        return 'Gmail отклонил логин или пароль. Создайте новый пароль приложения.'
    if 'account has been disabled' in text or 'suspended' in text:
        return 'Аккаунт Google временно заблокирован — подождите разморозки.'
    if 'connection' in text or 'timed out' in text or 'network' in text:
        return 'Нет связи с smtp.gmail.com (сеть или firewall на сервере).'
    if 'ssl' in text or 'eof' in text:
        return 'Ошибка SSL при подключении к Gmail. Попробуйте порт 587 в email_config.py.'
    line = errors[-1].split(': ', 1)[-1]
    return (line[:200] + '…') if len(line) > 200 else line





def _smtp_send(host, port, user, password, from_addr, to_addr, msg_str, use_ssl):

    """Подключение к SMTP; при сбое повтор через IPv4."""

    timeout = 30

    context = ssl.create_default_context()

    errors = []



    for force_ipv4 in (False, True):

        try:

            if force_ipv4:

                real_getaddrinfo = socket.getaddrinfo



                def ipv4_only(h, p, *args, **kwargs):

                    return real_getaddrinfo(h, p, socket.AF_INET, socket.SOCK_STREAM)



                socket.getaddrinfo = ipv4_only



            if use_ssl:

                server = smtplib.SMTP_SSL(host, port, timeout=timeout, context=context)

            else:

                server = smtplib.SMTP(host, port, timeout=timeout)

                server.ehlo()

                server.starttls(context=context)

                server.ehlo()



            try:

                server.login(user, password)

                server.sendmail(from_addr, [to_addr], msg_str)

            finally:

                try:

                    server.quit()

                except smtplib.SMTPServerDisconnected:

                    pass

            return None

        except Exception as exc:

            label = 'IPv4' if force_ipv4 else 'обычное'

            errors.append(f'{label}: {exc}')

        finally:

            if force_ipv4:

                socket.getaddrinfo = real_getaddrinfo



    return errors





def send_email(to_addr, subject, body):

    if not to_addr:

        return False, 'Не указан адрес получателя'



    smtp = get_smtp_settings()

    if not is_email_configured():

        print(

            f'[Email] SMTP не настроен (email_config.py на сервере)\n'

            f'  To: {to_addr}\n  {subject}\n'

        )

        return False, 'Укажите пароль приложения Gmail в email_config.py на сервере'



    msg = MIMEText(body, 'plain', 'utf-8')

    msg['Subject'] = subject

    msg['From'] = smtp['from']

    msg['To'] = to_addr



    msg_str = msg.as_string()

    if smtp['port'] == 465:

        modes = [(465, True)]

    elif smtp['port'] == 587:

        modes = [(587, False), (465, True)]

    else:

        modes = [(465, True), (587, False)]



    all_errors = []

    for port, use_ssl in modes:

        errs = _smtp_send(

            smtp['host'],

            port,

            smtp['user'],

            smtp['password'],

            smtp['from'],

            to_addr,

            msg_str,

            use_ssl,

        )

        if errs is None:

            mode = 'SSL' if use_ssl else 'STARTTLS'

            print(f'[Email] Отправлено ({mode}:{port}): {to_addr} — {subject}')

            return True, None

        all_errors.extend(f'{port} — {e}' for e in errs)



    print('[Email error] Не удалось подключиться к Gmail:')

    for line in all_errors:

        print(f'  {line}')

    return False, format_smtp_error(all_errors)





def send_reminder_scheduled_email(to_addr, login, title, deadline, remind_minutes, group_name=None):
    """Письмо сразу после сохранения задачи с напоминанием (подтверждение, что почта работает)."""
    if not to_addr or not is_email_configured():
        return False, None
    deadline_fmt = (deadline or '').replace('T', ' ')[:16]
    if group_name:
        subject = f'Напоминание запланировано: {title}'
        body = (
            f'Здравствуйте, {login}!\n\n'
            f'По задаче «{title}» в группе «{group_name}» напоминание на email '
            f'придёт за {remind_minutes} мин. до дедлайна.\n'
            f'Дедлайн: {deadline_fmt}\n'
        )
    else:
        subject = f'Напоминание запланировано: {title}'
        body = (
            f'Здравствуйте, {login}!\n\n'
            f'По задаче «{title}» напоминание на email придёт за {remind_minutes} мин. '
            f'до дедлайна.\n'
            f'Дедлайн: {deadline_fmt}\n'
        )
    return send_email(to_addr, subject, body)


def _notify_user(user_id, message, link=None):

    add_notification(user_id, 'task_reminder', message, link=link)





def process_reminders():

    _process_personal_tasks()

    _process_group_tasks()





def _process_personal_tasks():

    for row in get_personal_tasks_for_reminder():

        task_id, title, deadline, remind_minutes, user_id, login, email = row

        if not should_send_reminder(deadline, remind_minutes):

            continue



        deadline_fmt = deadline.replace('T', ' ')[:16]

        message = f'Напоминание: задача «{title}» — дедлайн {deadline_fmt}'

        link = '/'



        _notify_user(user_id, message, link=link)



        if email:
            ok, err = send_email(
                email,
                f'Напоминание: {title}',
                f'Здравствуйте, {login}!\n\n'
                f'Через {remind_minutes} мин. наступит дедлайн по задаче «{title}».\n'
                f'Дедлайн: {deadline_fmt}\n',
            )
            if not ok:
                print(f'[Email] Напоминание (личная задача {task_id}): {err}')

        mark_task_reminder_sent(task_id)





def _process_group_tasks():

    for row in get_group_tasks_for_reminder():

        task_id, title, deadline, remind_minutes, group_id, group_name = row

        if not should_send_reminder(deadline, remind_minutes):

            continue



        deadline_fmt = deadline.replace('T', ' ')[:16]

        link = f'/group/{group_id}'

        message = (

            f'Группа «{group_name}»: задача «{title}» — дедлайн {deadline_fmt}'

        )



        for user_id, email, login in get_group_member_emails(group_id):

            _notify_user(user_id, message, link=link)

            if email:
                ok, err = send_email(
                    email,
                    f'Напоминание (группа {group_name}): {title}',
                    f'Здравствуйте, {login}!\n\n'
                    f'Через {remind_minutes} мин. дедлайн по задаче «{title}» в группе «{group_name}».\n'
                    f'Дедлайн: {deadline_fmt}\n',
                )
                if not ok:
                    print(f'[Email] Напоминание (группа {group_id}, задача {task_id}): {err}')

        mark_group_task_reminder_sent(task_id)

