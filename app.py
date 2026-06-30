import os
import threading
import time
import uuid
from calendar import monthrange
from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Flask,
    flash,
    g,
    get_flashed_messages,
    jsonify,
    make_response,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.utils import secure_filename

from auth_utils import hash_password, needs_rehash, verify_password
from security import (
    build_security_headers,
    check_rate_limit,
    get_csrf_token,
    regenerate_session,
    safe_redirect_target,
    validate_csrf,
    validate_image_upload,
    validate_password,
)

from appearance import (
    ACCENT_PRESETS,
    BACKGROUND_PRESETS,
    STYLE_PRESETS,
    accent_css_vars,
    find_custom_avatar,
    normalize_hex,
    remove_custom_avatar,
    resolve_background_style,
    validate_background,
)
from database import (
    accept_invite,
    add_group_task,
    add_group_message,
    add_member,
    add_note,
    add_notification,
    add_task,
    add_task_history,
    add_user,
    can_add_tasks,
    can_complete_tasks,
    can_delete_tasks,
    can_invite,
    can_manage_group,
    can_send_chat,
    complete_group_task,
    complete_task,
    create_group,
    create_invite_by_login,
    create_invite_link,
    create_password_reset_token,
    decline_invite,
    delete_group,
    delete_group_message,
    delete_group_task,
    delete_note,
    delete_task,
    get_active_link_invite,
    get_calendar_tasks,
    get_group,
    get_group_members,
    get_group_message,
    get_group_messages,
    get_group_messages_initial,
    get_group_task,
    get_group_tasks,
    get_invite,
    get_invite_by_token,
    get_member_role,
    get_note,
    get_notes,
    get_notifications,
    get_password_reset_token,
    get_task,
    get_task_history,
    get_tasks,
    get_unread_notification_count,
    get_unread_chat_notification_count,
    get_site_visit_summary,
    get_site_visits,
    get_user,
    get_user_by_id,
    get_user_for_login,
    log_site_visit,
    get_user_groups,
    init_db,
    is_admin,
    is_group_member,
    is_user_banned,
    add_user_report,
    get_admin_stats,
    get_all_users_admin,
    get_admin_user_ids,
    get_pending_reports_count,
    get_user_reports,
    get_report,
    has_pending_report,
    set_user_banned,
    set_user_site_role,
    update_report_status,
    LOGIN_RE,
    mark_all_notifications_read,
    mark_notification_read,
    mark_password_reset_used,
    remove_member,
    set_member_role,
    update_group_message,
    update_group_task,
    update_note,
    update_task,
    update_user_email,
    update_user_login,
    update_user_password,
    get_user_theme,
    get_user_appearance,
    update_user_appearance,
    update_user_theme,
    get_user_language,
    update_user_language,
)
from i18n import (
    LANGUAGES,
    SUPPORTED_LANGS,
    format_notification,
    get_chat_i18n,
    get_remind_choices,
    get_remind_labels,
    get_role_labels,
    get_month_name,
    get_weekday_short,
    invite_error_message,
    normalize_lang,
    t,
)
from task_history import (
    diff_task_snapshots,
    format_history_entry,
    task_snapshot_from_form,
    task_snapshot_from_row,
)
from task_utils import filter_sort_tasks, group_task_dict, note_dict, personal_task_dict, tasks_list_revision

app = Flask(__name__)
_secret = os.environ.get('SECRET_KEY')
if not _secret:
    if __name__ == '__main__':
        _secret = 'dev-secret-change-me-in-production'
    else:
        raise RuntimeError('SECRET_KEY environment variable is required')
app.secret_key = _secret
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024

USE_HTTPS = os.environ.get('USE_HTTPS', '').lower() in ('1', 'true', 'yes')
BEHIND_PROXY = os.environ.get('BEHIND_PROXY', '1').lower() in ('1', 'true', 'yes')
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=USE_HTTPS,
)

if BEHIND_PROXY:
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CHAT_UPLOAD_DIR = os.path.join(_BASE_DIR, 'static', 'uploads', 'chat')
BG_UPLOAD_DIR = os.path.join(_BASE_DIR, 'static', 'uploads', 'backgrounds')
AVATAR_UPLOAD_DIR = os.path.join(_BASE_DIR, 'static', 'uploads', 'avatars')
for _upload_dir in (CHAT_UPLOAD_DIR, BG_UPLOAD_DIR, AVATAR_UPLOAD_DIR):
    os.makedirs(_upload_dir, mode=0o755, exist_ok=True)
    os.chmod(_upload_dir, 0o755)
CHAT_ALLOWED_EXT = frozenset({'png', 'jpg', 'jpeg', 'gif', 'webp'})
PROFILE_IMAGE_EXT = frozenset({'jpg', 'jpeg', 'png', 'webp'})

VISIT_LOG_SKIP_ENDPOINTS = frozenset({
    'static',
    'group_tasks_poll',
    'group_chat_messages',
    'api_language',
    'api_theme',
})
BANNED_ALLOWED_ENDPOINTS = frozenset({
    'static',
    'blocked',
    'login',
    'register',
    'logout',
    'forgot_password',
    'reset_password',
})
_visit_log_throttle = {}


def visit_log_viewer_login():
    return os.environ.get('VISIT_LOG_LOGIN', '').strip()


def ban_contact_telegram():
    handle = os.environ.get('BAN_CONTACT_TELEGRAM', 'support').strip().lstrip('@')
    return handle or 'support'


def can_view_visit_log(user_id):
    viewer = visit_log_viewer_login()
    if not viewer or user_id is None:
        return False
    user = get_user_by_id(user_id)
    return bool(user and user[1].lower() == viewer.lower())


def _should_log_visit():
    if request.method != 'GET':
        return False
    if request.endpoint in VISIT_LOG_SKIP_ENDPOINTS:
        return False
    if request.path.startswith('/static'):
        return False
    return 'user_id' in session


def _record_visit(action='view'):
    user_id = session.get('user_id')
    if not user_id:
        return
    user = get_user_by_id(user_id)
    if not user:
        return
    login = user[1]
    path = request.path
    if action == 'view':
        key = (user_id, path)
        now = time.time()
        if now - _visit_log_throttle.get(key, 0) < 45:
            return
        _visit_log_throttle[key] = now
    log_site_visit(user_id, login, path, action)


def _save_upload_file(storage, dest_path):
    storage.save(dest_path)
    os.chmod(dest_path, 0o644)

init_db()


def resolve_language():
    if 'user_id' in session:
        return get_user_language(session['user_id'])
    cookie = request.cookies.get('lang')
    if cookie in SUPPORTED_LANGS:
        return cookie
    best = request.accept_languages.best_match(SUPPORTED_LANGS)
    return best or 'ru'


def flash_t(key, category='success', **kwargs):
    flash(t(key, resolve_language(), **kwargs), category)


def language_response(resp, lang):
    resp.set_cookie('lang', lang, max_age=365 * 24 * 3600, samesite='Lax')
    return resp


@app.before_request
def validate_session():
    """После удаления БД старая cookie с user_id ломает приложение."""
    g.lang = resolve_language()
    if request.endpoint == 'static':
        return
    user_id = session.get('user_id')
    if user_id is None:
        validate_csrf()
        return
    if get_user_by_id(user_id) is not None:
        if is_user_banned(user_id):
            session.clear()
            if request.endpoint not in BANNED_ALLOWED_ENDPOINTS:
                return redirect(url_for('blocked'))
        validate_csrf()
        return
    session.clear()
    validate_csrf()
    if request.endpoint not in ('login', 'register', 'static'):
        flash_t('flash.db_reset', 'success')


@app.context_processor
def inject_csrf():
    return {'csrf_token': get_csrf_token}


@app.after_request
def apply_security_headers(response):
    if _should_log_visit() and response.status_code < 400:
        _record_visit('view')
    for header, value in build_security_headers(USE_HTTPS).items():
        response.headers[header] = value
    return response


@app.errorhandler(403)
def handle_forbidden(_err):
    if request.method == 'POST' and (
        request.path.startswith('/api/')
        or '/chat/' in request.path
    ):
        return jsonify({'error': 'csrf'}), 403
    flash_t('flash.csrf_failed', 'error')
    return redirect(safe_redirect_target(request.referrer))


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login', next=request.url))
        if get_user_by_id(session['user_id']) is None:
            session.clear()
            flash_t('flash.session_invalid', 'error')
            return redirect(url_for('login', next=request.url))
        if is_user_banned(session['user_id']):
            session.clear()
            return redirect(url_for('blocked'))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login', next=request.url))
        if not is_admin(session['user_id']):
            flash_t('flash.admin_only', 'error')
            return redirect(url_for('home'))
        return view(*args, **kwargs)
    return wrapped


def group_access_required(view):
    @wraps(view)
    def wrapped(group_id, *args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login', next=request.url))
        if not is_group_member(group_id, session['user_id']):
            flash_t('flash.no_group_access', 'error')
            return redirect(url_for('groups'))
        return view(group_id, *args, **kwargs)
    return wrapped


def resolve_appearance():
    if 'user_id' in session:
        return get_user_appearance(session['user_id'])
    return {
        'theme': request.cookies.get('theme', 'dark')
        if request.cookies.get('theme') in ('dark', 'light') else 'dark',
        'accent_color': normalize_hex(request.cookies.get('accent_color', '#2267e7')),
        'background': validate_background(request.cookies.get('background', 'default')),
    }


def resolve_theme():
    return resolve_appearance()['theme']


def appearance_response(resp, appearance):
    theme_response(resp, appearance['theme'])
    resp.set_cookie('accent_color', appearance['accent_color'], max_age=365 * 24 * 3600, samesite='Lax')
    resp.set_cookie('background', appearance['background'], max_age=365 * 24 * 3600, samesite='Lax')
    return resp


def build_appearance_context(appearance):
    theme = appearance['theme']
    accent_vars = accent_css_vars(appearance['accent_color'], theme)
    bg = resolve_background_style(
        appearance['background'],
        _BASE_DIR,
        session.get('user_id'),
        url_for,
    )
    return {
        'theme': theme,
        'appearance': appearance,
        'accent_color': accent_vars['accent'],
        'accent_hover': accent_vars['accent_hover'],
        'accent_soft': accent_vars['accent_soft'],
        'link_color': accent_vars['link'],
        'link_soft': accent_vars['link_soft'],
        'bg_image_url': bg['image_url'],
        'bg_gradient': bg['gradient'],
        'bg_id': bg['bg_id'],
    }


def theme_response(resp, theme):
    resp.set_cookie('theme', theme, max_age=365 * 24 * 3600, samesite='Lax')
    return resp


def resolve_avatar_url(user_id):
    rel = find_custom_avatar(_BASE_DIR, user_id)
    if rel:
        return url_for('static', filename=rel)
    return None


@app.context_processor
def inject_globals():
    lang = resolve_language()
    appearance = resolve_appearance()
    base = {
        'current_lang': lang,
        'languages': LANGUAGES,
        't': lambda key, **kw: t(key, lang, **kw),
        'role_labels': get_role_labels(lang),
        'remind_choices': get_remind_choices(lang),
        'remind_labels': get_remind_labels(lang),
        'chat_i18n': get_chat_i18n(lang),
        'format_notification': lambda row: format_notification(row, lang),
        **build_appearance_context(appearance),
    }
    if 'user_id' in session:
        user = get_user_by_id(session['user_id'])
        uid = session['user_id']
        base.update({
            'current_login': user[1] if user else '',
            'current_avatar_url': resolve_avatar_url(uid),
            'unread_count': get_unread_notification_count(uid),
            'unread_chat_count': get_unread_chat_notification_count(uid),
            'can_view_visit_log': can_view_visit_log(uid),
            'is_admin': is_admin(uid),
            'admin_pending_reports': get_pending_reports_count() if is_admin(uid) else 0,
        })
        return base
    base.update({
        'current_login': '',
        'current_avatar_url': None,
        'unread_count': 0,
        'unread_chat_count': 0,
        'can_view_visit_log': False,
        'is_admin': False,
        'admin_pending_reports': 0,
    })
    return base


def parse_remind_minutes(raw):
    if not raw:
        return None
    try:
        value = int(raw)
        return value if value > 0 else None
    except (TypeError, ValueError):
        return None


def notify_reminder_scheduled(user_id, title, deadline, remind_minutes, group_name=None):
    from reminders import is_email_configured, send_reminder_scheduled_email

    if not remind_minutes or not deadline:
        return
    user = get_user_by_id(user_id)
    if not user or not user[3] or not is_email_configured():
        return
    ok, err = send_reminder_scheduled_email(
        user[3], user[1], title, deadline, remind_minutes, group_name
    )
    if ok:
        flash_t('flash.remind_email_ok', 'success')
    elif err:
        flash(f'{t("flash.remind_email_fail", g.lang)} {err}', 'error')


def log_task_event(task_type, task_id, user_id, action, details=None):
    add_task_history(task_type, task_id, user_id, action, details)


def history_for_template(task_type, task_id, lang):
    rows = get_task_history(task_type, task_id)
    return [format_history_entry(row, lang) for row in rows]


def parse_chat_mentions(text):
    import re
    users = set()
    if not text:
        return users
    for match in re.finditer(r'@user:([^\s@]+)', text):
        users.add(match.group(1))
    return users


def notify_chat_mentions(group_id, author_id, text):
    from reminders import is_email_configured, send_email

    mentioned = parse_chat_mentions(text)
    if not mentioned:
        return
    group = get_group(group_id)
    author = get_user_by_id(author_id)
    if not group or not author:
        return
    members = {m[1]: m[0] for m in get_group_members(group_id)}
    for login in mentioned:
        user_id = members.get(login)
        if not user_id or user_id == author_id:
            continue
        add_notification(
            user_id,
            'chat_mention',
            link=f'/group/{group_id}',
            message_key='notif.chat_mention',
            message_params={'author': author[1], 'group': group[1]},
        )
        target = get_user_by_id(user_id)
        if target and target[3] and is_email_configured():
            subject = t('notif.chat_mention', get_user_language(user_id),
                          author=author[1], group=group[1])
            send_email(target[3], f'Task Manager: {subject}', subject)[0]


def notify_group_chat_message(group_id, author_id, text, has_image=False):
    group = get_group(group_id)
    author = get_user_by_id(author_id)
    if not group or not author:
        return

    mentioned_ids = set()
    members = {m[1]: m[0] for m in get_group_members(group_id)}
    if text:
        for login in parse_chat_mentions(text):
            uid = members.get(login)
            if uid:
                mentioned_ids.add(uid)

    if text:
        preview = text if len(text) <= 80 else text[:77] + '…'
        message_key = 'notif.chat_message'
        params = {'author': author[1], 'group': group[1], 'preview': preview}
    else:
        message_key = 'notif.chat_message_photo'
        params = {'author': author[1], 'group': group[1]}

    link = f'/group/{group_id}#group-chat'
    for member_id, _login, _role in get_group_members(group_id):
        if member_id == author_id or member_id in mentioned_ids:
            continue
        add_notification(
            member_id,
            'chat_message',
            link=link,
            message_key=message_key,
            message_params=params,
        )


def start_reminder_scheduler(flask_app):
    def loop():
        while True:
            with flask_app.app_context():
                try:
                    from reminders import process_reminders
                    process_reminders()
                except Exception as exc:
                    print(f'[Напоминания] ошибка: {exc}')
            time.sleep(60)

    thread = threading.Thread(target=loop, daemon=True)
    thread.start()


_scheduler_started = False


def init_production(flask_app):
    """Start background jobs once when the app is loaded by WSGI."""
    global _scheduler_started
    if _scheduler_started:
        return
    start_reminder_scheduler(flask_app)
    _scheduler_started = True


@app.route('/', methods=['GET', 'POST'])
@login_required
def home():
    if request.method == 'POST':
        title = request.form['title'].strip()
        deadline = request.form.get('deadline') or None
        priority = request.form.get('priority', 'normal')
        remind = parse_remind_minutes(request.form.get('remind_minutes'))
        description = request.form.get('description', '').strip() or None
        if remind and not deadline:
            flash_t('flash.remind_need_deadline', 'error')
            return redirect(url_for('home'))
        task_id = add_task(title, session['user_id'], deadline, priority, remind, description)
        log_task_event('personal', task_id, session['user_id'], 'created')
        notify_reminder_scheduled(session['user_id'], title, deadline, remind)
        return redirect(url_for('home'))

    q = request.args.get('q', '')
    status = request.args.get('status', 'all')
    sort = request.args.get('sort', 'deadline')
    rows = get_tasks(session['user_id'])
    tasks = [personal_task_dict(r) for r in rows]
    now = datetime.now().isoformat()
    tasks = filter_sort_tasks(tasks, now, q, status, sort)
    return render_template(
        'index.html', tasks=tasks, now=now, q=q, status=status, sort=sort,
    )


@app.route('/task/<int:task_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_task(task_id):
    row = get_task(task_id, session['user_id'])
    if not row or row[2]:
        flash_t('flash.task_not_found', 'error')
        return redirect(url_for('home'))
    if request.method == 'POST':
        title = request.form['title'].strip()
        deadline = request.form.get('deadline') or None
        priority = request.form.get('priority', 'normal')
        remind = parse_remind_minutes(request.form.get('remind_minutes'))
        description = request.form.get('description', '').strip() or None
        if remind and not deadline:
            flash_t('flash.remind_need_deadline', 'error')
            return redirect(url_for('edit_task', task_id=task_id))
        old_snap = task_snapshot_from_row(row)
        new_snap = task_snapshot_from_form(title, deadline, priority, remind, description)
        if update_task(task_id, session['user_id'], title, deadline, priority, remind, description):
            changes = diff_task_snapshots(old_snap, new_snap)
            if changes:
                log_task_event('personal', task_id, session['user_id'], 'updated', changes)
            flash_t('flash.task_updated', 'success')
            notify_reminder_scheduled(session['user_id'], title, deadline, remind)
        else:
            flash_t('flash.task_not_found', 'error')
        return redirect(url_for('home'))
    task = personal_task_dict(row)
    history = history_for_template('personal', task_id, g.lang)
    return render_template('edit_task.html', task=task, group_id=None, history=history)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        if not check_rate_limit('register', 5, 3600):
            flash_t('flash.rate_limited', 'error')
            return render_template('register.html')
        login = request.form['login'].strip()
        password = request.form['password']
        email = request.form.get('email', '').strip() or None
        if not LOGIN_RE.match(login):
            flash_t('flash.login_invalid', 'error')
        elif not validate_password(password):
            flash_t('flash.password_short', 'error')
        elif get_user(login):
            flash_t('flash.login_taken', 'error')
        else:
            add_user(login, hash_password(password), email)
            flash_t('flash.register_ok', 'success')
            return redirect(url_for('login'))
    return render_template('register.html')


@app.route('/blocked')
def blocked_page():
    handle = ban_contact_telegram()
    return render_template(
        'blocked.html',
        telegram=handle,
        telegram_url=f'https://t.me/{handle}',
    )


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        if not check_rate_limit('login', 10, 900):
            flash_t('flash.rate_limited', 'error')
            return render_template('login.html', next=request.form.get('next', ''))
        login_name = request.form['login']
        password = request.form['password']
        auth = get_user_for_login(login_name)
        if auth and verify_password(auth[2], password):
            if int(auth[3]) != 0:
                return redirect(url_for('blocked'))
            user_id = auth[0]
            if needs_rehash(auth[2]):
                update_user_password(user_id, hash_password(password))
            user = get_user_by_id(user_id)
            log_site_visit(user_id, user[1], '/login', 'login')
            get_flashed_messages()
            regenerate_session(user_id)
            user_appearance = get_user_appearance(user_id)
            next_url = request.args.get('next') or request.form.get('next')
            lang = get_user_language(user_id)
            resp = redirect(safe_redirect_target(next_url))
            return language_response(appearance_response(resp, user_appearance), lang)
        flash_t('flash.bad_credentials', 'error')
        return render_template('login.html', next=request.form.get('next', ''))
    return render_template('login.html', next=request.args.get('next', ''))


@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    from reminders import is_email_configured, send_email

    if request.method == 'POST':
        if not check_rate_limit('forgot_password', 5, 3600):
            flash_t('flash.rate_limited', 'error')
            return redirect(url_for('login'))
        login_name = request.form.get('login', '').strip()
        user = get_user(login_name) if login_name else None
        if user and user[3] and is_email_configured():
            token = create_password_reset_token(user[0])
            reset_url = url_for('reset_password', token=token, _external=True)
            subject = t('auth.reset_email_subject', g.lang)
            body = t('auth.reset_email_body', g.lang, link=reset_url)
            send_email(user[3], subject, body)[0]
        flash_t('flash.reset_sent', 'success')
        return redirect(url_for('login'))
    return render_template('forgot_password.html')


@app.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    row = get_password_reset_token(token)
    if not row or row[3] or datetime.fromisoformat(row[2]) < datetime.now():
        flash_t('flash.reset_invalid', 'error')
        return redirect(url_for('login'))
    if request.method == 'POST':
        new_pw = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')
        if not validate_password(new_pw):
            flash_t('flash.password_short', 'error')
        elif new_pw != confirm:
            flash_t('flash.password_mismatch', 'error')
        else:
            update_user_password(row[1], hash_password(new_pw))
            mark_password_reset_used(row[0])
            flash_t('flash.reset_done', 'success')
            return redirect(url_for('login'))
    return render_template('reset_password.html', token=token)


@app.route('/notes', methods=['GET', 'POST'])
@login_required
def notes_page():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        content = request.form.get('content', '').strip() or None
        if title:
            add_note(session['user_id'], title, content)
            flash_t('flash.note_saved', 'success')
        return redirect(url_for('notes_page'))
    notes = [note_dict(row) for row in get_notes(session['user_id'])]
    return render_template('notes.html', notes=notes)


@app.route('/notes/<int:note_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_note(note_id):
    note = get_note(note_id, session['user_id'])
    if not note:
        flash_t('flash.note_not_found', 'error')
        return redirect(url_for('notes_page'))
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        content = request.form.get('content', '').strip() or None
        if not title:
            flash_t('flash.note_title_required', 'error')
        elif update_note(note_id, session['user_id'], title, content):
            flash_t('flash.note_saved', 'success')
            return redirect(url_for('notes_page'))
    return render_template('edit_note.html', note=note)


@app.route('/notes/<int:note_id>/delete', methods=['POST'])
@login_required
def delete_note_route(note_id):
    delete_note(note_id, session['user_id'])
    flash_t('flash.note_deleted', 'success')
    return redirect(url_for('notes_page'))


@app.route('/pomodoro')
@login_required
def pomodoro_page():
    return render_template('pomodoro.html')


@app.route('/calendar', methods=['GET', 'POST'])
@login_required
def calendar_page():
    today = datetime.now()
    year = request.args.get('year', today.year, type=int)
    month = request.args.get('month', today.month, type=int)
    if request.method == 'POST':
        year = request.form.get('year', today.year, type=int)
        month = request.form.get('month', today.month, type=int)
        selected_day = request.form.get('calendar_day', type=int)
        title = request.form.get('title', '').strip()
        deadline = request.form.get('deadline') or None
        priority = request.form.get('priority', 'normal')
        remind = parse_remind_minutes(request.form.get('remind_minutes'))
        description = request.form.get('description', '').strip() or None

        if month < 1:
            month, year = 12, year - 1
        elif month > 12:
            month, year = 1, year + 1
        days_in_month = monthrange(year, month)[1]

        if not selected_day or selected_day < 1 or selected_day > days_in_month:
            flash_t('calendar.pick_day', 'error')
        elif remind and not deadline:
            flash_t('flash.remind_need_deadline', 'error')
        elif title:
            time_part = 'T12:00'
            if deadline:
                normalized = deadline.strip().replace(' ', 'T')
                if len(normalized) >= 16 and normalized[10] == 'T':
                    time_part = normalized[10:16]
            deadline = f'{year:04d}-{month:02d}-{selected_day:02d}{time_part}'
            task_id = add_task(title, session['user_id'], deadline, priority, remind, description)
            log_task_event('personal', task_id, session['user_id'], 'created')
            notify_reminder_scheduled(session['user_id'], title, deadline, remind)
            flash_t('flash.task_added', 'success')
        redirect_kwargs = {'year': year, 'month': month}
        if selected_day and 1 <= selected_day <= days_in_month:
            redirect_kwargs['day'] = selected_day
        return redirect(url_for('calendar_page', **redirect_kwargs))

    if month < 1:
        month, year = 12, year - 1
    elif month > 12:
        month, year = 1, year + 1

    first_day = datetime(year, month, 1)
    days_in_month = monthrange(year, month)[1]
    range_start = first_day.isoformat()
    if month == 12:
        range_end = datetime(year + 1, 1, 1).isoformat()
    else:
        range_end = datetime(year, month + 1, 1).isoformat()

    rows = get_calendar_tasks(session['user_id'], range_start, range_end)
    by_date = {}
    for row in rows:
        dl = row[2]
        if not dl:
            continue
        day_key = dl[:10]
        by_date.setdefault(day_key, []).append({
            'id': row[0],
            'title': row[1],
            'done': bool(row[3]),
            'priority': row[4] or 'normal',
            'group_id': row[5],
            'group_name': row[6],
            'source': row[7],
        })

    start_offset = first_day.weekday()
    prev_month = month - 1 if month > 1 else 12
    prev_year = year if month > 1 else year - 1
    next_month = month + 1 if month < 12 else 1
    next_year = year if month < 12 else year + 1

    selected_day = request.args.get('day', type=int)
    if selected_day is None and today.year == year and today.month == month:
        selected_day = today.day

    return render_template(
        'calendar.html',
        year=year,
        month=month,
        by_date=by_date,
        start_offset=start_offset,
        days_in_month=days_in_month,
        prev_year=prev_year,
        prev_month=prev_month,
        next_year=next_year,
        next_month=next_month,
        today_iso=today.date().isoformat(),
        selected_day=selected_day if selected_day and 1 <= selected_day <= days_in_month else None,
        month_label=get_month_name(month, g.lang),
        weekdays=get_weekday_short(g.lang),
    )


@app.route('/api/language', methods=['POST'])
def api_language():
    data = request.get_json(silent=True) or {}
    lang = normalize_lang(data.get('lang') or request.form.get('lang'))
    if lang not in SUPPORTED_LANGS:
        return jsonify({'error': 'invalid language'}), 400
    if 'user_id' in session:
        update_user_language(session['user_id'], lang)
    resp = make_response(jsonify({'lang': lang}))
    return language_response(resp, lang)


@app.route('/api/theme', methods=['POST'])
def api_theme():
    data = request.get_json(silent=True) or {}
    theme = data.get('theme', 'dark')
    if theme not in ('dark', 'light'):
        return jsonify({'error': 'Неверная тема'}), 400
    if 'user_id' in session:
        update_user_theme(session['user_id'], theme)
    resp = make_response(jsonify({'theme': theme}))
    appearance = resolve_appearance()
    appearance['theme'] = theme
    return appearance_response(resp, appearance)


@app.route('/complete/<int:task_id>', methods=['POST'])
@login_required
def complete(task_id):
    row = get_task(task_id, session['user_id'])
    if row and not row[2]:
        complete_task(task_id, session['user_id'])
        log_task_event('personal', task_id, session['user_id'], 'completed')
    return redirect(url_for('home'))


@app.route('/delete/<int:task_id>', methods=['POST'])
@login_required
def delete(task_id):
    row = get_task(task_id, session['user_id'])
    if row:
        log_task_event('personal', task_id, session['user_id'], 'deleted')
        delete_task(task_id, session['user_id'])
    return redirect(url_for('home'))


@app.route('/logout', methods=['POST'])
def logout():
    session.pop('user_id', None)
    return redirect(url_for('login'))


def match_style_preset(appearance):
    accent = normalize_hex(appearance.get('accent_color', '#2267e7'))
    for pid, preset in STYLE_PRESETS.items():
        if (
            appearance.get('theme') == preset['theme']
            and appearance.get('background') == preset['background']
            and accent == normalize_hex(ACCENT_PRESETS[preset['accent']])
        ):
            return pid
    return ''


@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    from reminders import get_smtp_settings, is_email_configured, send_email

    user = get_user_by_id(session['user_id'])
    email = user[3] if user and len(user) > 3 else None
    login = user[1] if user else ''
    smtp = get_smtp_settings()
    avatar_url = resolve_avatar_url(session['user_id'])

    if request.method == 'POST':
        action = request.form.get('action', 'save_email')

        if action == 'login':
            new_login = request.form.get('login', '').strip()
            ok, err = update_user_login(session['user_id'], new_login)
            if ok:
                flash_t('flash.login_updated', 'success')
            elif err == 'taken':
                flash_t('flash.login_taken', 'error')
            else:
                flash_t('flash.login_invalid', 'error')
            return redirect(url_for('profile'))

        if action == 'password':
            current = request.form.get('current_password', '')
            new_pw = request.form.get('new_password', '')
            confirm = request.form.get('confirm_password', '')
            u = get_user_by_id(session['user_id'])
            if not u or not verify_password(u[2], current):
                flash_t('flash.password_wrong', 'error')
            elif not validate_password(new_pw):
                flash_t('flash.password_short', 'error')
            elif new_pw != confirm:
                flash_t('flash.password_mismatch', 'error')
            else:
                update_user_password(session['user_id'], hash_password(new_pw))
                flash_t('flash.password_saved', 'success')
            return redirect(url_for('profile'))

        if action == 'upload_avatar':
            file = request.files.get('avatar_file')
            if not file or not file.filename:
                flash_t('flash.pick_image', 'error')
            else:
                ok, save_ext = validate_image_upload(file, PROFILE_IMAGE_EXT)
                if not ok:
                    flash_t('flash.image_types', 'error')
                else:
                    remove_custom_avatar(_BASE_DIR, session['user_id'])
                    _save_upload_file(
                        file,
                        os.path.join(AVATAR_UPLOAD_DIR, f'{session["user_id"]}.{save_ext}'),
                    )
                    flash_t('flash.avatar_uploaded', 'success')
            return redirect(url_for('profile'))

        if action == 'remove_avatar':
            remove_custom_avatar(_BASE_DIR, session['user_id'])
            flash_t('flash.avatar_removed', 'success')
            return redirect(url_for('profile'))

        if action == 'test':
            if not email:
                flash_t('flash.email_first', 'error')
            elif not is_email_configured():
                flash_t('flash.smtp_config', 'error')
            else:
                ok, err = send_email(
                    email,
                    'Тест: Таск-менеджер',
                    'Письмо отправлено. Напоминания работают.',
                )
                if ok:
                    flash_t('flash.test_sent', 'success')
                elif err:
                    flash(f'{t("flash.test_fail", g.lang)} {err}', 'error')
                else:
                    flash_t('flash.test_fail', 'error')
            return redirect(url_for('profile'))

        new_email = request.form.get('email', '').strip() or None
        update_user_email(session['user_id'], new_email)
        flash_t('flash.email_saved', 'success')
        return redirect(url_for('profile'))

    return render_template(
        'profile.html',
        login=login,
        email=email,
        avatar_url=avatar_url,
        smtp_from=smtp['from'],
        smtp_ready=is_email_configured(),
    )


@app.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    current_appearance = get_user_appearance(session['user_id'])

    if request.method == 'POST':
        action = request.form.get('action', 'save')

        if action == 'theme':
            theme = request.form.get('theme', 'dark')
            if theme in ('dark', 'light'):
                appearance = update_user_appearance(session['user_id'], theme=theme)
                flash_t('flash.theme_saved', 'success')
                resp = redirect(url_for('settings'))
                return appearance_response(resp, appearance)
            return redirect(url_for('settings'))

        if action == 'appearance':
            theme = request.form.get('theme', 'dark')
            accent = normalize_hex(request.form.get('accent_color', '#2267e7'))
            background = validate_background(request.form.get('background', 'default'))
            preset_id = request.form.get('style_preset', '').strip()
            if preset_id and preset_id in STYLE_PRESETS:
                p = STYLE_PRESETS[preset_id]
                theme = p['theme']
                accent = ACCENT_PRESETS[p['accent']]
                background = p['background']
            appearance = update_user_appearance(
                session['user_id'],
                theme=theme,
                accent_color=accent,
                background=background,
            )
            flash_t('flash.appearance_saved', 'success')
            resp = redirect(url_for('settings'))
            return appearance_response(resp, appearance)

        if action == 'upload_background':
            file = request.files.get('background_file')
            if not file or not file.filename:
                flash_t('flash.pick_image', 'error')
            else:
                ok, save_ext = validate_image_upload(file, PROFILE_IMAGE_EXT)
                if not ok:
                    flash_t('flash.image_types', 'error')
                else:
                    for old in ('jpg', 'jpeg', 'png', 'webp'):
                        old_path = os.path.join(BG_UPLOAD_DIR, f'{session["user_id"]}.{old}')
                        if os.path.isfile(old_path):
                            os.remove(old_path)
                    _save_upload_file(
                        file,
                        os.path.join(BG_UPLOAD_DIR, f'{session["user_id"]}.{save_ext}'),
                    )
                    appearance = update_user_appearance(
                        session['user_id'], background='custom'
                    )
                    flash_t('flash.bg_uploaded', 'success')
                    resp = redirect(url_for('settings'))
                    return appearance_response(resp, appearance)
            return redirect(url_for('settings'))

        if action == 'language':
            lang = normalize_lang(request.form.get('language', 'ru'))
            if lang in SUPPORTED_LANGS:
                update_user_language(session['user_id'], lang)
                flash_t('flash.language_saved', 'success')
                resp = redirect(url_for('settings'))
                return language_response(resp, lang)
            return redirect(url_for('settings'))

        return redirect(url_for('settings'))

    return render_template(
        'settings.html',
        current_appearance=current_appearance,
        matched_style_preset=match_style_preset(current_appearance),
        accent_presets=ACCENT_PRESETS,
        background_presets=BACKGROUND_PRESETS,
        style_presets=STYLE_PRESETS,
    )


@app.route('/groups', methods=['GET', 'POST'])
@login_required
def groups():
    if request.method == 'POST':
        name = request.form['name']
        group_id = create_group(name, session['user_id'])
        add_member(group_id, session['user_id'], 'owner')
        flash_t('flash.group_created', 'success', name=name)
        return redirect(url_for('groups'))

    user_groups = get_user_groups(session['user_id'])
    return render_template('groups.html', groups=user_groups)


@app.route('/group/<int:group_id>', methods=['GET', 'POST'])
@group_access_required
def group(group_id):
    role = get_member_role(group_id, session['user_id'])

    if request.method == 'POST':
        action = request.form.get('action', 'add_task')

        if action == 'add_task':
            if not can_add_tasks(role):
                flash_t('flash.no_add_tasks', 'error')
            else:
                title = request.form['title'].strip()
                deadline = request.form.get('deadline') or None
                priority = request.form.get('priority', 'normal')
                remind = parse_remind_minutes(request.form.get('remind_minutes'))
                description = request.form.get('description', '').strip() or None
                if remind and not deadline:
                    flash_t('flash.remind_need_deadline', 'error')
                else:
                    gid = add_group_task(
                        title, group_id, deadline, priority, remind, description,
                        created_by=session['user_id'],
                    )
                    log_task_event('group', gid, session['user_id'], 'created')
                    group_row = get_group(group_id)
                    notify_reminder_scheduled(
                        session['user_id'],
                        title,
                        deadline,
                        remind,
                        group_row[1] if group_row else None,
                    )
                    flash_t('flash.task_added', 'success')

        elif action == 'invite_login':
            if not can_invite(role):
                flash_t('flash.no_invite', 'error')
            else:
                login_name = request.form.get('login', '').strip()
                _, err = create_invite_by_login(group_id, session['user_id'], login_name)
                if err:
                    flash(invite_error_message(err, g.lang), 'error')
                else:
                    flash_t('flash.invite_sent', 'success', login=login_name)

        elif action == 'invite_link':
            if not can_invite(role):
                flash_t('flash.no_link', 'error')
            else:
                create_invite_link(group_id, session['user_id'])
                flash_t('flash.link_created', 'success')

        elif action == 'remove_member':
            if not can_manage_group(role):
                flash_t('flash.no_remove', 'error')
            else:
                member_id = int(request.form['member_id'])
                if member_id == session['user_id']:
                    flash_t('flash.cant_remove_self', 'error')
                else:
                    remove_member(group_id, member_id)
                    flash_t('flash.member_removed', 'success')

        elif action == 'set_role':
            if not can_manage_group(role):
                flash_t('flash.no_role_change', 'error')
            else:
                member_id = int(request.form['member_id'])
                new_role = request.form['role']
                set_member_role(group_id, member_id, new_role)
                flash_t('flash.role_updated', 'success')

        elif action == 'ban_user':
            if not is_admin(session['user_id']):
                flash_t('flash.admin_only', 'error')
            else:
                member_id = int(request.form['member_id'])
                if member_id == session['user_id']:
                    flash_t('flash.admin_self_ban', 'error')
                else:
                    if set_user_banned(member_id, True):
                        flash_t('flash.admin_updated', 'success')
                    else:
                        flash_t('flash.ban_failed', 'error')

        elif action == 'unban_user':
            if not is_admin(session['user_id']):
                flash_t('flash.admin_only', 'error')
            else:
                member_id = int(request.form['member_id'])
                if set_user_banned(member_id, False):
                    flash_t('flash.admin_updated', 'success')
                else:
                    flash_t('flash.ban_failed', 'error')

        elif action == 'delete_group':
            if not can_manage_group(role):
                flash_t('flash.no_delete_group', 'error')
            else:
                ok, result = delete_group(group_id, session['user_id'])
                if ok:
                    for rel_path in result:
                        if not rel_path:
                            continue
                        full_path = os.path.join(_BASE_DIR, 'static', rel_path.replace('/', os.sep))
                        if os.path.isfile(full_path):
                            try:
                                os.remove(full_path)
                            except OSError:
                                pass
                    flash_t('flash.group_deleted', 'success')
                    return redirect(url_for('groups'))
                else:
                    flash_t('flash.no_delete_group', 'error')

        return redirect(url_for('group', group_id=group_id))

    group_data = get_group(group_id)
    members = [
        (m[0], m[1], m[2], is_user_banned(m[0]))
        for m in get_group_members(group_id)
    ]
    invite_token = get_active_link_invite(group_id)
    invite_url = None
    if invite_token:
        invite_url = url_for('invite_by_link', token=invite_token, _external=True)
    now = datetime.now().isoformat()
    chat_members = [{'id': m[0], 'login': m[1], 'role': m[2]} for m in members]
    rows = get_group_tasks(group_id)
    all_tasks = [group_task_dict(r) for r in rows]
    q = request.args.get('q', '')
    status = request.args.get('status', 'all')
    sort = request.args.get('sort', 'deadline')
    tasks = filter_sort_tasks(all_tasks, now, q, status, sort)
    chat_tasks = [{'id': t['id'], 'title': t['title'], 'done': t['done']} for t in all_tasks]
    tasks_rev = tasks_list_revision(all_tasks)
    return render_template(
        'group.html',
        group=group_data,
        tasks=tasks,
        tasks_rev=tasks_rev,
        members=members,
        chat_members=chat_members,
        chat_tasks=chat_tasks,
        role=role,
        role_labels=get_role_labels(g.lang),
        can_add=can_add_tasks(role),
        can_delete=can_delete_tasks(role),
        can_complete=can_complete_tasks(role),
        can_invite=can_invite(role),
        can_manage=can_manage_group(role),
        can_chat=can_send_chat(role),
        invite_url=invite_url,
        now=now,
        q=q,
        status=status,
        sort=sort,
    )


@app.route('/group/<int:group_id>/tasks/poll')
@group_access_required
def group_tasks_poll(group_id):
    role = get_member_role(group_id, session['user_id'])
    now = datetime.now().isoformat()
    rows = get_group_tasks(group_id)
    all_tasks = [group_task_dict(r) for r in rows]
    q = request.args.get('q', '')
    status = request.args.get('status', 'all')
    sort = request.args.get('sort', 'deadline')
    tasks = filter_sort_tasks(all_tasks, now, q, status, sort)
    revision = tasks_list_revision(all_tasks)
    chat_tasks = [{'id': t['id'], 'title': t['title'], 'done': t['done']} for t in all_tasks]
    client_rev = request.args.get('rev', '')

    if client_rev == revision:
        return jsonify({'changed': False, 'rev': revision, 'chat_tasks': chat_tasks})

    html = render_template(
        '_group_task_list.html',
        tasks=tasks,
        group_id=group_id,
        can_add=can_add_tasks(role),
        can_delete=can_delete_tasks(role),
        can_complete=can_complete_tasks(role),
        now=now,
    )
    return jsonify({
        'changed': True,
        'rev': revision,
        'html': html,
        'chat_tasks': chat_tasks,
    })


@app.route('/group/<int:group_id>/task/<int:task_id>/edit', methods=['GET', 'POST'])
@group_access_required
def edit_group_task(group_id, task_id):
    role = get_member_role(group_id, session['user_id'])
    row = get_group_task(task_id, group_id)
    if not row or row[2] or not can_add_tasks(role):
        flash_t('flash.task_not_found', 'error')
        return redirect(url_for('group', group_id=group_id))
    if request.method == 'POST':
        title = request.form['title'].strip()
        deadline = request.form.get('deadline') or None
        priority = request.form.get('priority', 'normal')
        remind = parse_remind_minutes(request.form.get('remind_minutes'))
        description = request.form.get('description', '').strip() or None
        if remind and not deadline:
            flash_t('flash.remind_need_deadline', 'error')
            return redirect(url_for('edit_group_task', group_id=group_id, task_id=task_id))
        old_snap = task_snapshot_from_row(row, is_group=True)
        new_snap = task_snapshot_from_form(title, deadline, priority, remind, description)
        if update_group_task(task_id, group_id, title, deadline, priority, remind, description):
            changes = diff_task_snapshots(old_snap, new_snap)
            if changes:
                log_task_event('group', task_id, session['user_id'], 'updated', changes)
            flash_t('flash.task_updated', 'success')
        return redirect(url_for('group', group_id=group_id))
    task = group_task_dict(row)
    history = history_for_template('group', task_id, g.lang)
    return render_template('edit_task.html', task=task, group_id=group_id, history=history)


@app.route('/group/<int:group_id>/complete/<int:task_id>', methods=['POST'])
@group_access_required
def group_complete(group_id, task_id):
    role = get_member_role(group_id, session['user_id'])
    if not can_complete_tasks(role):
        flash_t('flash.no_complete', 'error')
    else:
        complete_group_task(task_id, group_id, session['user_id'])
        log_task_event('group', task_id, session['user_id'], 'completed')
    return redirect(url_for('group', group_id=group_id))


@app.route('/group/<int:group_id>/delete/<int:task_id>', methods=['POST'])
@group_access_required
def group_delete(group_id, task_id):
    role = get_member_role(group_id, session['user_id'])
    if not can_delete_tasks(role):
        flash_t('flash.no_delete', 'error')
    else:
        log_task_event('group', task_id, session['user_id'], 'deleted')
        delete_group_task(task_id, group_id)
    return redirect(url_for('group', group_id=group_id))


def _chat_message_json(row, current_user_id):
    msg_id, text, image_path, created_at, user_id, login = row[:6]
    edited_at = row[6] if len(row) > 6 else None
    return {
        'id': msg_id,
        'login': login,
        'text': text or '',
        'image_url': url_for('static', filename=image_path) if image_path else None,
        'created_at': created_at,
        'edited_at': edited_at,
        'own': user_id == current_user_id,
    }


@app.route('/group/<int:group_id>/chat/messages')
@group_access_required
def group_chat_messages(group_id):
    after_id = request.args.get('after', 0, type=int)
    if after_id:
        rows = get_group_messages(group_id, after_id)
    else:
        rows = get_group_messages_initial(group_id)
    return jsonify({
        'messages': [_chat_message_json(r, session['user_id']) for r in rows],
    })


@app.route('/group/<int:group_id>/chat/send', methods=['POST'])
@group_access_required
def group_chat_send(group_id):
    role = get_member_role(group_id, session['user_id'])
    if not can_send_chat(role):
        return jsonify({'error': 'Наблюдатель не может отправлять сообщения'}), 403

    text = (request.form.get('text') or '').strip()
    image_path = None

    file = request.files.get('image')
    if file and file.filename:
        ok, save_ext = validate_image_upload(file, CHAT_ALLOWED_EXT)
        if not ok:
            return jsonify({'error': 'Допустимы: PNG, JPG, GIF, WEBP'}), 400
        filename = f'{uuid.uuid4().hex}.{save_ext}'
        safe_name = secure_filename(filename)
        _save_upload_file(file, os.path.join(CHAT_UPLOAD_DIR, safe_name))
        image_path = f'uploads/chat/{safe_name}'

    if not text and not image_path:
        return jsonify({'error': 'Введите текст или прикрепите фото'}), 400

    msg_id = add_group_message(group_id, session['user_id'], text or None, image_path)
    notify_group_chat_message(group_id, session['user_id'], text, has_image=bool(image_path))
    if text:
        notify_chat_mentions(group_id, session['user_id'], text)
    user = get_user_by_id(session['user_id'])
    row = (msg_id, text or None, image_path, datetime.now().isoformat(), user[0], user[1], None, 0)
    return jsonify({'message': _chat_message_json(row, session['user_id'])})


@app.route('/group/<int:group_id>/chat/<int:message_id>/edit', methods=['POST'])
@group_access_required
def group_chat_edit(group_id, message_id):
    role = get_member_role(group_id, session['user_id'])
    if not can_send_chat(role):
        return jsonify({'error': 'forbidden'}), 403
    text = (request.form.get('text') or request.get_json(silent=True) or {}).get('text', '')
    text = text.strip() if isinstance(text, str) else ''
    if not text:
        return jsonify({'error': 'empty'}), 400
    if not update_group_message(message_id, group_id, session['user_id'], text):
        return jsonify({'error': 'forbidden'}), 403
    notify_chat_mentions(group_id, session['user_id'], text)
    row = get_group_message(message_id, group_id)
    return jsonify({'message': _chat_message_json(row, session['user_id'])})


@app.route('/group/<int:group_id>/chat/<int:message_id>/delete', methods=['POST'])
@group_access_required
def group_chat_delete(group_id, message_id):
    role = get_member_role(group_id, session['user_id'])
    if not can_send_chat(role):
        return jsonify({'error': 'forbidden'}), 403
    if not delete_group_message(message_id, group_id, session['user_id']):
        return jsonify({'error': 'forbidden'}), 403
    return jsonify({'ok': True, 'id': message_id})


@app.route('/invite/<token>')
@login_required
def invite_by_link(token):
    invite = get_invite_by_token(token)
    if not invite:
        flash_t('flash.link_invalid', 'error')
        return redirect(url_for('groups'))

    ok, err = accept_invite(invite[0], session['user_id'])
    if not ok:
        flash(invite_error_message(err, g.lang), 'error')
        return redirect(url_for('groups'))

    if err == 'already_member':
        flash_t('flash.already_in_group', 'success')
    else:
        flash_t('flash.joined_group', 'success')
    return redirect(url_for('group', group_id=invite[1]))


@app.route('/invites/<int:invite_id>/accept', methods=['POST'])
@login_required
def invite_accept(invite_id):
    invite = get_invite(invite_id)
    ok, err = accept_invite(invite_id, session['user_id'])
    if not ok:
        flash(invite_error_message(err, g.lang), 'error')
        return redirect(url_for('notifications_page'))

    if err == 'already_member':
        flash_t('flash.already_member', 'success')
    else:
        flash_t('flash.invite_accepted', 'success')
    group_id = invite[1] if invite else None
    if group_id:
        return redirect(url_for('group', group_id=group_id))
    return redirect(url_for('groups'))


@app.route('/invites/<int:invite_id>/decline', methods=['POST'])
@login_required
def invite_decline(invite_id):
    ok, err = decline_invite(invite_id, session['user_id'])
    if not ok:
        flash(invite_error_message(err, g.lang), 'error')
    else:
        flash_t('flash.invite_declined', 'success')
    return redirect(url_for('notifications_page'))


@app.route('/visits')
@login_required
def visits_page():
    if not can_view_visit_log(session['user_id']):
        flash_t('flash.visits_forbidden', 'error')
        return redirect(url_for('home'))
    login_filter = request.args.get('login', '').strip() or None
    summary = get_site_visit_summary(30)
    visits = get_site_visits(300, login_filter)
    return render_template(
        'visits.html',
        summary=summary,
        visits=visits,
        login_filter=login_filter or '',
    )


@app.route('/notifications')
@login_required
def notifications_page():
    notifications = get_notifications(session['user_id'])
    return render_template('notifications.html', notifications=notifications)


@app.route('/notifications/<int:notification_id>/read', methods=['POST'])
@login_required
def notification_read(notification_id):
    mark_notification_read(notification_id, session['user_id'])
    return redirect(url_for('notifications_page'))


@app.route('/notifications/read-all', methods=['POST'])
@login_required
def notifications_read_all():
    mark_all_notifications_read(session['user_id'])
    flash_t('flash.all_read', 'success')
    return redirect(url_for('notifications_page'))


def notify_admins_new_report(reporter_id, reported_user_id, report_id):
    reporter = get_user_by_id(reporter_id)
    reported = get_user_by_id(reported_user_id)
    if not reporter or not reported:
        return
    for admin_id in get_admin_user_ids():
        add_notification(
            admin_id,
            'user_report',
            link=f'/admin/reports?status=pending#report-{report_id}',
            related_id=report_id,
            message_key='notif.user_report',
            message_params={'reporter': reporter[1], 'reported': reported[1]},
        )


@app.route('/report/<int:user_id>', methods=['GET', 'POST'])
@login_required
def report_user(user_id):
    if user_id == session['user_id']:
        flash_t('flash.report_self', 'error')
        return redirect(url_for('home'))

    reported = get_user_by_id(user_id)
    if not reported:
        flash_t('flash.report_invalid', 'error')
        return redirect(url_for('home'))

    group_id = request.args.get('group_id', type=int) or request.form.get('group_id', type=int)
    if group_id and not is_group_member(group_id, session['user_id']):
        group_id = None

    back_url = url_for('group', group_id=group_id) if group_id else url_for('groups')

    if request.method == 'POST':
        if not check_rate_limit('report', 5, 3600):
            flash_t('flash.rate_limited', 'error')
            return redirect(back_url)
        reason = (request.form.get('reason') or '').strip()
        if len(reason) < 10:
            flash_t('flash.report_reason_required', 'error')
            return render_template(
                'report_user.html',
                reported=reported,
                group_id=group_id,
                back_url=back_url,
            )
        if has_pending_report(session['user_id'], user_id):
            flash_t('flash.report_duplicate', 'error')
            return redirect(back_url)
        report_id = add_user_report(session['user_id'], user_id, reason, group_id)
        notify_admins_new_report(session['user_id'], user_id, report_id)
        flash_t('flash.report_sent', 'success')
        return redirect(back_url)

    return render_template(
        'report_user.html',
        reported=reported,
        group_id=group_id,
        back_url=back_url,
    )


@app.route('/admin')
@admin_required
def admin_dashboard():
    stats = get_admin_stats()
    recent_reports = get_user_reports(status='pending', limit=5)
    return render_template(
        'admin/dashboard.html',
        stats=stats,
        recent_reports=recent_reports,
    )


@app.route('/admin/users', methods=['GET', 'POST'])
@admin_required
def admin_users():
    if request.method == 'POST':
        target_id = request.form.get('user_id', type=int)
        action = request.form.get('action', '')
        if not target_id:
            flash_t('flash.report_invalid', 'error')
        elif target_id == session['user_id'] and action in ('make_admin', 'make_user', 'ban'):
            flash_t('flash.admin_self_role' if action != 'ban' else 'flash.admin_self_ban', 'error')
        elif action == 'make_admin':
            set_user_site_role(target_id, 'admin')
            flash_t('flash.admin_updated', 'success')
        elif action == 'make_user':
            set_user_site_role(target_id, 'user')
            flash_t('flash.admin_updated', 'success')
        elif action == 'ban':
            if set_user_banned(target_id, True):
                flash_t('flash.admin_updated', 'success')
            else:
                flash_t('flash.ban_failed', 'error')
        elif action == 'unban':
            if set_user_banned(target_id, False):
                flash_t('flash.admin_updated', 'success')
            else:
                flash_t('flash.ban_failed', 'error')
        return redirect(url_for('admin_users'))

    users = get_all_users_admin()
    return render_template('admin/users.html', users=users)


@app.route('/admin/reports', methods=['GET', 'POST'])
@admin_required
def admin_reports():
    status_filter = request.args.get('status', '').strip() or None
    if status_filter == 'all':
        status_filter = None

    if request.method == 'POST':
        report_id = request.form.get('report_id', type=int)
        action = request.form.get('action', '')
        note = (request.form.get('admin_note') or '').strip() or None
        if action == 'review':
            update_report_status(report_id, 'reviewed', session['user_id'], note)
        elif action == 'dismiss':
            update_report_status(report_id, 'dismissed', session['user_id'], note)
        elif action == 'ban_user':
            report = get_report(report_id)
            if report:
                set_user_banned(report[11], True)
                update_report_status(report_id, 'reviewed', session['user_id'], note)
        flash_t('flash.admin_updated', 'success')
        return redirect(url_for('admin_reports', status=status_filter or 'all'))

    reports = get_user_reports(status=status_filter)
    return render_template(
        'admin/reports.html',
        reports=reports,
        status_filter=status_filter or 'all',
    )


if __name__ == '__main__':
    if os.environ.get('WERKZEUG_RUN_MAIN') == 'true' or not app.debug:
        start_reminder_scheduler(app)
        print('Фоновые напоминания: проверка каждую минуту')
    debug = os.environ.get('FLASK_DEBUG', '0').lower() in ('1', 'true', 'yes')
    app.run(debug=debug)
