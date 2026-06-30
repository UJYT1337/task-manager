import json
import os
import re
import secrets
from datetime import datetime, timedelta

from db import connect

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Legacy SQLite file — only used by scripts/migrate_sqlite_to_mysql.py
DB_PATH = os.path.join(_BASE_DIR, 'tasks.db')

ROLES = ('owner', 'member', 'spectator')
LOGIN_RE = re.compile(r'^[a-zA-Z0-9_]{3,32}$')


def _connect():
    return connect()


def init_db():
    conn = _connect()
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            login VARCHAR(32) NOT NULL UNIQUE,
            password VARCHAR(255) NOT NULL,
            email VARCHAR(255) NULL,
            theme VARCHAR(10) DEFAULT 'dark',
            accent_color VARCHAR(32) DEFAULT '#2267e7',
            background VARCHAR(64) DEFAULT 'default',
            language VARCHAR(8) DEFAULT 'ru',
            site_role VARCHAR(16) DEFAULT 'user',
            banned TINYINT DEFAULT 0
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS tasks (
            id INT AUTO_INCREMENT PRIMARY KEY,
            title TEXT NOT NULL,
            done TINYINT DEFAULT 0,
            deadline VARCHAR(64) NULL,
            priority VARCHAR(16) DEFAULT 'normal',
            user_id INT NULL,
            remind_minutes INT NULL,
            reminder_sent TINYINT DEFAULT 0,
            description TEXT NULL,
            created_at VARCHAR(64) NULL,
            completed_at VARCHAR(64) NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS `groups` (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            owner_id INT NULL,
            FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS group_members (
            group_id INT NOT NULL,
            user_id INT NOT NULL,
            role VARCHAR(16) DEFAULT 'member',
            PRIMARY KEY (group_id, user_id),
            FOREIGN KEY (group_id) REFERENCES `groups`(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS group_tasks (
            id INT AUTO_INCREMENT PRIMARY KEY,
            title TEXT NOT NULL,
            done TINYINT DEFAULT 0,
            deadline VARCHAR(64) NULL,
            priority VARCHAR(16) DEFAULT 'normal',
            group_id INT NULL,
            remind_minutes INT NULL,
            reminder_sent TINYINT DEFAULT 0,
            description TEXT NULL,
            created_by INT NULL,
            created_at VARCHAR(64) NULL,
            completed_by INT NULL,
            completed_at VARCHAR(64) NULL,
            FOREIGN KEY (group_id) REFERENCES `groups`(id) ON DELETE CASCADE,
            FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
            FOREIGN KEY (completed_by) REFERENCES users(id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS invites (
            id INT AUTO_INCREMENT PRIMARY KEY,
            group_id INT NOT NULL,
            inviter_id INT NOT NULL,
            invitee_id INT NULL,
            token VARCHAR(128) NULL UNIQUE,
            status VARCHAR(16) DEFAULT 'pending',
            created_at VARCHAR(64) NULL,
            expires_at VARCHAR(64) NULL,
            FOREIGN KEY (group_id) REFERENCES `groups`(id) ON DELETE CASCADE,
            FOREIGN KEY (inviter_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (invitee_id) REFERENCES users(id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS notifications (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            type VARCHAR(32) NOT NULL,
            message TEXT NOT NULL,
            link VARCHAR(512) NULL,
            `read` TINYINT DEFAULT 0,
            created_at VARCHAR(64) NULL,
            related_id INT NULL,
            message_key VARCHAR(64) NULL,
            message_data TEXT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS group_messages (
            id INT AUTO_INCREMENT PRIMARY KEY,
            group_id INT NOT NULL,
            user_id INT NOT NULL,
            text TEXT NULL,
            image_path VARCHAR(512) NULL,
            created_at VARCHAR(64) NULL,
            edited_at VARCHAR(64) NULL,
            deleted TINYINT DEFAULT 0,
            FOREIGN KEY (group_id) REFERENCES `groups`(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ''')

    _migrate_schema(cursor)
    conn.commit()
    conn.close()


def _migrate_schema(cursor):
    _ensure_column(cursor, 'users', 'email', 'VARCHAR(255) NULL')
    _ensure_column(cursor, 'users', 'theme', "VARCHAR(10) DEFAULT 'dark'")
    _ensure_column(cursor, 'users', 'accent_color', "VARCHAR(32) DEFAULT '#2267e7'")
    _ensure_column(cursor, 'users', 'background', "VARCHAR(64) DEFAULT 'default'")
    _ensure_column(cursor, 'users', 'language', "VARCHAR(8) DEFAULT 'ru'")
    _ensure_column(cursor, 'users', 'site_role', "VARCHAR(16) DEFAULT 'user'")
    _ensure_column(cursor, 'users', 'banned', 'TINYINT DEFAULT 0')
    _ensure_column(cursor, 'tasks', 'remind_minutes', 'INT NULL')
    _ensure_column(cursor, 'tasks', 'reminder_sent', 'TINYINT DEFAULT 0')
    _ensure_column(cursor, 'group_tasks', 'remind_minutes', 'INT NULL')
    _ensure_column(cursor, 'group_tasks', 'reminder_sent', 'TINYINT DEFAULT 0')
    _ensure_column(cursor, 'tasks', 'description', 'TEXT NULL')
    _ensure_column(cursor, 'tasks', 'created_at', 'VARCHAR(64) NULL')
    _ensure_column(cursor, 'tasks', 'completed_at', 'VARCHAR(64) NULL')
    _ensure_column(cursor, 'group_tasks', 'description', 'TEXT NULL')
    _ensure_column(cursor, 'group_tasks', 'created_by', 'INT NULL')
    _ensure_column(cursor, 'group_tasks', 'created_at', 'VARCHAR(64) NULL')
    _ensure_column(cursor, 'group_tasks', 'completed_by', 'INT NULL')
    _ensure_column(cursor, 'group_tasks', 'completed_at', 'VARCHAR(64) NULL')
    _ensure_column(cursor, 'group_messages', 'edited_at', 'VARCHAR(64) NULL')
    _ensure_column(cursor, 'group_messages', 'deleted', 'TINYINT DEFAULT 0')
    _ensure_column(cursor, 'notifications', 'message_key', 'VARCHAR(64) NULL')
    _ensure_column(cursor, 'notifications', 'message_data', 'TEXT NULL')
    _backfill_task_timestamps(cursor)
    _ensure_tables(cursor)


def _ensure_tables(cursor):
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS password_reset_tokens (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            token VARCHAR(128) NOT NULL UNIQUE,
            expires_at VARCHAR(64) NOT NULL,
            used TINYINT DEFAULT 0,
            created_at VARCHAR(64) NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS task_history (
            id INT AUTO_INCREMENT PRIMARY KEY,
            task_type VARCHAR(16) NOT NULL,
            task_id INT NOT NULL,
            user_id INT NULL,
            action VARCHAR(32) NOT NULL,
            details TEXT NULL,
            created_at VARCHAR(64) NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS notes (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            title VARCHAR(255) NOT NULL,
            content TEXT NULL,
            created_at VARCHAR(64) NULL,
            updated_at VARCHAR(64) NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ''')
    _ensure_index(
        cursor,
        'idx_task_history_task',
        'task_history',
        'task_type, task_id',
    )
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS site_visits (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            login VARCHAR(32) NOT NULL,
            path VARCHAR(512) NOT NULL,
            action VARCHAR(32) DEFAULT 'view',
            created_at VARCHAR(64) NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ''')
    _ensure_index(cursor, 'idx_site_visits_login', 'site_visits', 'login')
    _ensure_index(cursor, 'idx_site_visits_created', 'site_visits', 'created_at')
    _ensure_reports_table(cursor)
    _sync_admin_login(cursor)


def _ensure_reports_table(cursor):
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_reports (
            id INT AUTO_INCREMENT PRIMARY KEY,
            reporter_id INT NOT NULL,
            reported_user_id INT NOT NULL,
            group_id INT NULL,
            reason TEXT NOT NULL,
            status VARCHAR(16) DEFAULT 'pending',
            admin_note TEXT NULL,
            resolved_by INT NULL,
            created_at VARCHAR(64) NULL,
            resolved_at VARCHAR(64) NULL,
            FOREIGN KEY (reporter_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (reported_user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (group_id) REFERENCES `groups`(id) ON DELETE SET NULL,
            FOREIGN KEY (resolved_by) REFERENCES users(id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ''')
    _ensure_index(cursor, 'idx_user_reports_status', 'user_reports', 'status')


def _sync_admin_login(cursor):
    admin_login = os.environ.get('ADMIN_LOGIN', '').strip()
    if not admin_login:
        return
    cursor.execute(
        "UPDATE users SET site_role = 'admin' WHERE LOWER(login) = LOWER(%s)",
        (admin_login,),
    )


def _ensure_index(cursor, index_name, table, columns):
    cursor.execute(
        '''SELECT COUNT(*) FROM information_schema.statistics
           WHERE table_schema = DATABASE() AND table_name = %s AND index_name = %s''',
        (table, index_name),
    )
    if cursor.fetchone()[0]:
        return
    cursor.execute(f'CREATE INDEX {index_name} ON `{table}` ({columns})')


def _ensure_column(cursor, table, column, definition):
    cursor.execute(
        '''SELECT COUNT(*) FROM information_schema.columns
           WHERE table_schema = DATABASE() AND table_name = %s AND column_name = %s''',
        (table, column),
    )
    if cursor.fetchone()[0]:
        return
    cursor.execute(f'ALTER TABLE `{table}` ADD COLUMN `{column}` {definition}')


def _backfill_task_timestamps(cursor):
    now = datetime.now().isoformat()
    cursor.execute(
        "UPDATE tasks SET created_at = %s WHERE created_at IS NULL OR created_at = ''",
        (now,),
    )
    cursor.execute(
        "UPDATE group_tasks SET created_at = %s WHERE created_at IS NULL OR created_at = ''",
        (now,),
    )


# --- Permissions ---

def can_add_tasks(role):
    return role in ('owner', 'member')


def can_delete_tasks(role):
    return role in ('owner', 'member')


def can_complete_tasks(role):
    return role in ('owner', 'member')


def can_invite(role):
    return role in ('owner', 'member')


def can_manage_group(role):
    return role == 'owner'


def can_send_chat(role):
    return role in ('owner', 'member')


# --- Users ---

def add_user(login, password, email=None):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO users(login, password, email) VALUES (%s, %s, %s)",
        (login, password, email or None),
    )
    conn.commit()
    conn.close()


def update_user_email(user_id, email):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET email = %s WHERE id = %s", (email or None, user_id))
    conn.commit()
    conn.close()


def update_user_login(user_id, new_login):
    new_login = (new_login or '').strip()
    if not LOGIN_RE.match(new_login):
        return False, 'invalid'
    existing = get_user(new_login)
    if existing and existing[0] != user_id:
        return False, 'taken'
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET login = %s WHERE id = %s', (new_login, user_id))
    conn.commit()
    conn.close()
    return True, None


def update_user_password(user_id, password_hash):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET password = %s WHERE id = %s', (password_hash, user_id))
    conn.commit()
    conn.close()


def get_user_theme(user_id):
    user = get_user_by_id(user_id)
    if user and len(user) > 4 and user[4] in ('dark', 'light'):
        return user[4]
    return 'dark'


def update_user_theme(user_id, theme):
    if theme not in ('dark', 'light'):
        return
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET theme = %s WHERE id = %s", (theme, user_id))
    conn.commit()
    conn.close()


def get_user_language(user_id):
    user = get_user_by_id(user_id)
    if user and len(user) > 7 and user[7]:
        lang = user[7].lower().split('-')[0]
        if lang in ('ru', 'en', 'uk', 'de'):
            return lang
    return 'ru'


def update_user_language(user_id, language):
    if language not in ('ru', 'en', 'uk', 'de'):
        return
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET language = %s WHERE id = %s", (language, user_id))
    conn.commit()
    conn.close()


def get_user_appearance(user_id):
    user = get_user_by_id(user_id)
    if not user:
        return {
            'theme': 'dark',
            'accent_color': '#2267e7',
            'background': 'default',
        }
    theme = user[4] if len(user) > 4 and user[4] in ('dark', 'light') else 'dark'
    accent = user[5] if len(user) > 5 and user[5] else '#2267e7'
    background = user[6] if len(user) > 6 and user[6] else 'default'
    return {
        'theme': theme,
        'accent_color': accent,
        'background': background,
    }


def update_user_appearance(user_id, theme=None, accent_color=None, background=None):
    current = get_user_appearance(user_id)
    if theme in ('dark', 'light'):
        current['theme'] = theme
    if accent_color:
        current['accent_color'] = accent_color
    if background:
        current['background'] = background
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        '''UPDATE users SET theme = %s, accent_color = %s, background = %s WHERE id = %s''',
        (current['theme'], current['accent_color'], current['background'], user_id),
    )
    conn.commit()
    conn.close()
    return current


def get_user(login):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE login = %s", (login,))
    user = cursor.fetchone()
    conn.close()
    return user


def get_user_for_login(login):
    """id, login, password, banned — for auth checks."""
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        'SELECT id, login, password, COALESCE(banned, 0) FROM users WHERE login = %s',
        (login,),
    )
    row = cursor.fetchone()
    conn.close()
    return row


def get_user_by_id(user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()
    conn.close()
    return user


# --- Personal tasks ---

def add_task(title, user_id, deadline=None, priority='normal', remind_minutes=None, description=None):
    conn = _connect()
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute(
        '''INSERT INTO tasks (title, user_id, deadline, priority, remind_minutes, reminder_sent,
           description, created_at)
           VALUES (%s, %s, %s, %s, %s, 0, %s, %s)''',
        (title, user_id, deadline, priority, remind_minutes, description or None, now),
    )
    task_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return task_id


def get_task(task_id, user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM tasks WHERE id = %s AND user_id = %s', (task_id, user_id))
    row = cursor.fetchone()
    conn.close()
    return row


def get_tasks(user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        '''SELECT tasks.*, users.login FROM tasks
           JOIN users ON users.id = tasks.user_id
           WHERE tasks.user_id = %s
           ORDER BY tasks.id DESC''',
        (user_id,),
    )
    tasks = cursor.fetchall()
    conn.close()
    return tasks


def update_task(task_id, user_id, title, deadline=None, priority='normal',
                remind_minutes=None, description=None):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        '''UPDATE tasks SET title = %s, deadline = %s, priority = %s, remind_minutes = %s,
           description = %s, reminder_sent = 0
           WHERE id = %s AND user_id = %s AND done = 0''',
        (title, deadline, priority, remind_minutes, description or None, task_id, user_id),
    )
    updated = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return updated


def complete_task(task_id, user_id):
    conn = _connect()
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute(
        'UPDATE tasks SET done = 1, completed_at = %s WHERE id = %s AND user_id = %s',
        (now, task_id, user_id),
    )
    conn.commit()
    conn.close()


def delete_task(task_id, user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM task_history WHERE task_type = 'personal' AND task_id = %s", (task_id,))
    cursor.execute("DELETE FROM tasks WHERE id = %s AND user_id = %s", (task_id, user_id))
    conn.commit()
    conn.close()


# --- Groups ---

def create_group(name, owner_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO `groups` (name, owner_id) VALUES (%s, %s)", (name, owner_id))
    conn.commit()
    group_id = cursor.lastrowid
    conn.close()
    return group_id


def add_member(group_id, user_id, role='member'):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT IGNORE INTO group_members(group_id, user_id, role) VALUES (%s, %s, %s)",
        (group_id, user_id, role),
    )
    conn.commit()
    conn.close()


def is_group_member(group_id, user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT 1 FROM group_members WHERE group_id = %s AND user_id = %s",
        (group_id, user_id),
    )
    result = cursor.fetchone() is not None
    conn.close()
    return result


def get_member_role(group_id, user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT role FROM group_members WHERE group_id = %s AND user_id = %s",
        (group_id, user_id),
    )
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None


def get_user_groups(user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT `groups`.id, `groups`.name, group_members.role
        FROM `groups`
        JOIN group_members ON `groups`.id = group_members.group_id
        WHERE group_members.user_id = %s
        ORDER BY `groups`.name
    ''', (user_id,))
    groups = cursor.fetchall()
    conn.close()
    return groups


def get_group(group_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM `groups` WHERE id = %s", (group_id,))
    group = cursor.fetchone()
    conn.close()
    return group


def get_group_members(group_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT users.id, users.login, group_members.role
        FROM group_members
        JOIN users ON users.id = group_members.user_id
        WHERE group_members.group_id = %s
        ORDER BY
            CASE group_members.role
                WHEN 'owner' THEN 0
                WHEN 'member' THEN 1
                ELSE 2
            END,
            users.login
    ''', (group_id,))
    members = cursor.fetchall()
    conn.close()
    return members


def remove_member(group_id, user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM group_members WHERE group_id = %s AND user_id = %s AND role != 'owner'",
        (group_id, user_id),
    )
    conn.commit()
    conn.close()


def delete_group(group_id, user_id):
    if get_member_role(group_id, user_id) != 'owner':
        return False, 'not_owner'
    if not get_group(group_id):
        return False, 'not_found'

    conn = _connect()
    cursor = conn.cursor()

    cursor.execute('SELECT id FROM group_tasks WHERE group_id = %s', (group_id,))
    for (task_id,) in cursor.fetchall():
        cursor.execute(
            "DELETE FROM task_history WHERE task_type = 'group' AND task_id = %s",
            (task_id,),
        )
    cursor.execute('DELETE FROM group_tasks WHERE group_id = %s', (group_id,))

    cursor.execute(
        'SELECT image_path FROM group_messages WHERE group_id = %s AND image_path IS NOT NULL',
        (group_id,),
    )
    image_paths = [row[0] for row in cursor.fetchall() if row[0]]

    cursor.execute('DELETE FROM group_messages WHERE group_id = %s', (group_id,))
    cursor.execute('DELETE FROM invites WHERE group_id = %s', (group_id,))
    cursor.execute('DELETE FROM group_members WHERE group_id = %s', (group_id,))
    cursor.execute('DELETE FROM notifications WHERE link LIKE %s', (f'/group/{group_id}%',))
    cursor.execute('DELETE FROM `groups` WHERE id = %s', (group_id,))
    conn.commit()
    conn.close()
    return True, image_paths


def set_member_role(group_id, user_id, role):
    if role not in ROLES or role == 'owner':
        return
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE group_members SET role = %s WHERE group_id = %s AND user_id = %s AND role != 'owner'",
        (role, group_id, user_id),
    )
    conn.commit()
    conn.close()


# --- Group tasks ---

def get_group_tasks(group_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT group_tasks.*,
               creator.login AS creator_login,
               completer.login AS completer_login
        FROM group_tasks
        LEFT JOIN users creator ON creator.id = group_tasks.created_by
        LEFT JOIN users completer ON completer.id = group_tasks.completed_by
        WHERE group_tasks.group_id = %s
        ORDER BY group_tasks.id DESC
    ''', (group_id,))
    tasks = cursor.fetchall()
    conn.close()
    return tasks


def get_group_task(task_id, group_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        'SELECT * FROM group_tasks WHERE id = %s AND group_id = %s',
        (task_id, group_id),
    )
    row = cursor.fetchone()
    conn.close()
    return row


def add_group_task(title, group_id, deadline=None, priority='normal', remind_minutes=None,
                   description=None, created_by=None):
    conn = _connect()
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute(
        '''INSERT INTO group_tasks (title, group_id, deadline, priority, remind_minutes,
           reminder_sent, description, created_by, created_at)
           VALUES (%s, %s, %s, %s, %s, 0, %s, %s, %s)''',
        (title, group_id, deadline, priority, remind_minutes, description or None,
         created_by, now),
    )
    task_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return task_id


def update_group_task(task_id, group_id, title, deadline=None, priority='normal',
                      remind_minutes=None, description=None):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        '''UPDATE group_tasks SET title = %s, deadline = %s, priority = %s, remind_minutes = %s,
           description = %s, reminder_sent = 0
           WHERE id = %s AND group_id = %s AND done = 0''',
        (title, deadline, priority, remind_minutes, description or None, task_id, group_id),
    )
    updated = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return updated


def get_personal_tasks_for_reminder():
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT tasks.id, tasks.title, tasks.deadline, tasks.remind_minutes,
               users.id, users.login, users.email
        FROM tasks
        JOIN users ON users.id = tasks.user_id
        WHERE tasks.done = 0
          AND tasks.deadline IS NOT NULL
          AND tasks.remind_minutes IS NOT NULL
          AND tasks.reminder_sent = 0
    ''')
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_group_tasks_for_reminder():
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT group_tasks.id, group_tasks.title, group_tasks.deadline,
               group_tasks.remind_minutes, group_tasks.group_id, `groups`.name
        FROM group_tasks
        JOIN `groups` ON `groups`.id = group_tasks.group_id
        WHERE group_tasks.done = 0
          AND group_tasks.deadline IS NOT NULL
          AND group_tasks.remind_minutes IS NOT NULL
          AND group_tasks.reminder_sent = 0
    ''')
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_group_member_emails(group_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT users.id, users.email, users.login
        FROM group_members
        JOIN users ON users.id = group_members.user_id
        WHERE group_members.group_id = %s
          AND group_members.role != 'spectator'
          AND users.email IS NOT NULL
          AND users.email != ''
    ''', (group_id,))
    rows = cursor.fetchall()
    conn.close()
    return rows


def mark_task_reminder_sent(task_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("UPDATE tasks SET reminder_sent = 1 WHERE id = %s", (task_id,))
    conn.commit()
    conn.close()


def mark_group_task_reminder_sent(task_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("UPDATE group_tasks SET reminder_sent = 1 WHERE id = %s", (task_id,))
    conn.commit()
    conn.close()


def complete_group_task(task_id, group_id, user_id):
    conn = _connect()
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute(
        '''UPDATE group_tasks SET done = 1, completed_by = %s, completed_at = %s
           WHERE id = %s AND group_id = %s''',
        (user_id, now, task_id, group_id),
    )
    conn.commit()
    conn.close()


def delete_group_task(task_id, group_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM task_history WHERE task_type = 'group' AND task_id = %s", (task_id,))
    cursor.execute(
        "DELETE FROM group_tasks WHERE id = %s AND group_id = %s",
        (task_id, group_id),
    )
    conn.commit()
    conn.close()


# --- Invites ---

def _invite_expires():
    return (datetime.now() + timedelta(days=7)).isoformat()


def create_invite_by_login(group_id, inviter_id, invitee_login):
    invitee = get_user(invitee_login)
    if not invitee:
        return None, 'user_not_found'

    invitee_id = invitee[0]
    if is_group_member(group_id, invitee_id):
        return None, 'already_in_group'

    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT id FROM invites
        WHERE group_id = %s AND invitee_id = %s AND status = 'pending'
    ''', (group_id, invitee_id))
    if cursor.fetchone():
        conn.close()
        return None, 'invite_pending'

    cursor.execute('''
        INSERT INTO invites (group_id, inviter_id, invitee_id, expires_at)
        VALUES (%s, %s, %s, %s)
    ''', (group_id, inviter_id, invitee_id, _invite_expires()))
    invite_id = cursor.lastrowid
    conn.commit()
    conn.close()

    group = get_group(group_id)
    inviter = get_user_by_id(inviter_id)
    add_notification(
        invitee_id,
        'group_invite',
        link=f'/invites/{invite_id}/accept',
        related_id=invite_id,
        message_key='notif.group_invite',
        message_params={'inviter': inviter[1], 'group': group[1]},
    )
    return invite_id, None


def create_invite_link(group_id, inviter_id):
    token = secrets.token_urlsafe(32)
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE invites SET status = 'revoked'
        WHERE group_id = %s AND token IS NOT NULL AND status = 'pending'
    ''', (group_id,))
    cursor.execute('''
        INSERT INTO invites (group_id, inviter_id, token, expires_at)
        VALUES (%s, %s, %s, %s)
    ''', (group_id, inviter_id, token, _invite_expires()))
    conn.commit()
    conn.close()
    return token


def get_invite(invite_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM invites WHERE id = %s", (invite_id,))
    invite = cursor.fetchone()
    conn.close()
    return invite


def get_invite_by_token(token):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM invites WHERE token = %s AND status = 'pending'", (token,))
    invite = cursor.fetchone()
    conn.close()
    return invite


def get_active_link_invite(group_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT token FROM invites
        WHERE group_id = %s AND token IS NOT NULL AND status = 'pending'
        ORDER BY id DESC LIMIT 1
    ''', (group_id,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None


def _invite_valid(invite):
    if not invite or invite[5] != 'pending':
        return False
    if invite[7]:
        try:
            if datetime.fromisoformat(invite[7]) < datetime.now():
                return False
        except ValueError:
            pass
    return True


def accept_invite(invite_id, user_id):
    invite = get_invite(invite_id)
    if not _invite_valid(invite):
        return False, 'invite_invalid'

    group_id, inviter_id, invitee_id, token = invite[1], invite[2], invite[3], invite[4]

    if invitee_id and invitee_id != user_id:
        return False, 'invite_wrong_user'

    if is_group_member(group_id, user_id):
        _set_invite_status(invite_id, 'accepted')
        return True, 'already_member'

    add_member(group_id, user_id, 'member')
    _set_invite_status(invite_id, 'accepted')

    group = get_group(group_id)
    user = get_user_by_id(user_id)
    add_notification(
        inviter_id,
        'invite_accepted',
        link=f'/group/{group_id}',
        message_key='notif.invite_accepted',
        message_params={'user': user[1], 'group': group[1]},
    )
    return True, None


def decline_invite(invite_id, user_id):
    invite = get_invite(invite_id)
    if not _invite_valid(invite):
        return False, 'invite_invalid'

    if invite[3] and invite[3] != user_id:
        return False, 'no_access'

    _set_invite_status(invite_id, 'declined')

    group = get_group(invite[1])
    user = get_user_by_id(user_id)
    add_notification(
        invite[2],
        'invite_declined',
        message_key='notif.invite_declined',
        message_params={'user': user[1], 'group': group[1]},
    )
    return True, None


def _set_invite_status(invite_id, status):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("UPDATE invites SET status = %s WHERE id = %s", (status, invite_id))
    conn.commit()
    conn.close()


# --- Notifications ---

def add_notification(user_id, ntype, message=None, link=None, related_id=None,
                     message_key=None, message_params=None):
    data = json.dumps(message_params or {}, ensure_ascii=False) if message_key else None
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO notifications (user_id, type, message, link, related_id, message_key, message_data)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    ''', (user_id, ntype, message or '', link, related_id, message_key, data))
    conn.commit()
    conn.close()


def get_notifications(user_id, limit=50):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM notifications
        WHERE user_id = %s
        ORDER BY `read` ASC, created_at DESC
        LIMIT %s
    ''', (user_id, limit))
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_unread_notification_count(user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT COUNT(*) FROM notifications WHERE user_id = %s AND `read` = 0",
        (user_id,),
    )
    count = cursor.fetchone()[0]
    conn.close()
    return count


def get_unread_chat_notification_count(user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        """SELECT COUNT(*) FROM notifications
           WHERE user_id = %s AND `read` = 0 AND type IN ('chat_message', 'chat_mention')""",
        (user_id,),
    )
    count = cursor.fetchone()[0]
    conn.close()
    return count


def mark_notification_read(notification_id, user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE notifications SET `read` = 1 WHERE id = %s AND user_id = %s",
        (notification_id, user_id),
    )
    conn.commit()
    conn.close()


def mark_all_notifications_read(user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE notifications SET `read` = 1 WHERE user_id = %s AND `read` = 0",
        (user_id,),
    )
    conn.commit()
    conn.close()


# --- Group chat ---

def get_group_message(message_id, group_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        '''SELECT group_messages.id, group_messages.text, group_messages.image_path,
                  group_messages.created_at, group_messages.user_id, users.login,
                  group_messages.edited_at, group_messages.deleted
           FROM group_messages
           JOIN users ON users.id = group_messages.user_id
           WHERE group_messages.id = %s AND group_messages.group_id = %s''',
        (message_id, group_id),
    )
    row = cursor.fetchone()
    conn.close()
    return row


def update_group_message(message_id, group_id, user_id, text):
    conn = _connect()
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute(
        '''UPDATE group_messages SET text = %s, edited_at = %s
           WHERE id = %s AND group_id = %s AND user_id = %s AND deleted = 0''',
        (text, now, message_id, group_id, user_id),
    )
    ok = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return ok


def delete_group_message(message_id, group_id, user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        '''UPDATE group_messages SET deleted = 1, text = NULL
           WHERE id = %s AND group_id = %s AND user_id = %s''',
        (message_id, group_id, user_id),
    )
    ok = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return ok


def add_group_message(group_id, user_id, text=None, image_path=None):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO group_messages (group_id, user_id, text, image_path, created_at)
        VALUES (%s, %s, %s, %s, %s)
    ''', (group_id, user_id, text, image_path, datetime.now().isoformat()))
    msg_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return msg_id


def get_group_messages(group_id, after_id=0, limit=100):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT group_messages.id, group_messages.text, group_messages.image_path,
               group_messages.created_at, users.id, users.login,
               group_messages.edited_at, group_messages.deleted
        FROM group_messages
        JOIN users ON users.id = group_messages.user_id
        WHERE group_messages.group_id = %s AND group_messages.id > %s
          AND group_messages.deleted = 0
        ORDER BY group_messages.id ASC
        LIMIT %s
    ''', (group_id, after_id, limit))
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_group_messages_initial(group_id, limit=50):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT group_messages.id, group_messages.text, group_messages.image_path,
               group_messages.created_at, users.id, users.login,
               group_messages.edited_at, group_messages.deleted
        FROM group_messages
        JOIN users ON users.id = group_messages.user_id
        WHERE group_messages.group_id = %s AND group_messages.deleted = 0
        ORDER BY group_messages.id DESC
        LIMIT %s
    ''', (group_id, limit))
    rows = cursor.fetchall()
    conn.close()
    return list(reversed(rows))


# --- Password reset ---

def create_password_reset_token(user_id):
    token = secrets.token_urlsafe(32)
    expires = (datetime.now() + timedelta(hours=1)).isoformat()
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE password_reset_tokens SET used = 1 WHERE user_id = %s AND used = 0",
        (user_id,),
    )
    cursor.execute(
        '''INSERT INTO password_reset_tokens (user_id, token, expires_at)
           VALUES (%s, %s, %s)''',
        (user_id, token, expires),
    )
    conn.commit()
    conn.close()
    return token


def get_password_reset_token(token):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        '''SELECT id, user_id, expires_at, used FROM password_reset_tokens
           WHERE token = %s''',
        (token,),
    )
    row = cursor.fetchone()
    conn.close()
    return row


def mark_password_reset_used(token_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        'UPDATE password_reset_tokens SET used = 1 WHERE id = %s',
        (token_id,),
    )
    conn.commit()
    conn.close()


# --- Task history ---

def add_task_history(task_type, task_id, user_id, action, details=None):
    conn = _connect()
    cursor = conn.cursor()
    details_json = json.dumps(details, ensure_ascii=False) if details else None
    cursor.execute(
        '''INSERT INTO task_history (task_type, task_id, user_id, action, details, created_at)
           VALUES (%s, %s, %s, %s, %s, %s)''',
        (task_type, task_id, user_id, action, details_json, datetime.now().isoformat()),
    )
    conn.commit()
    conn.close()


def get_task_history(task_type, task_id, limit=50):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        '''SELECT task_history.id, task_history.action, task_history.details,
                  task_history.created_at, users.login
           FROM task_history
           LEFT JOIN users ON users.id = task_history.user_id
           WHERE task_history.task_type = %s AND task_history.task_id = %s
           ORDER BY task_history.id DESC
           LIMIT %s''',
        (task_type, task_id, limit),
    )
    rows = cursor.fetchall()
    conn.close()
    return [
        {
            'id': r[0],
            'action': r[1],
            'details': r[2],
            'created_at': r[3],
            'user_login': r[4],
        }
        for r in rows
    ]


# --- Notes ---

def get_notes(user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        '''SELECT id, title, content, created_at, updated_at FROM notes
           WHERE user_id = %s ORDER BY updated_at DESC, id DESC''',
        (user_id,),
    )
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_note(note_id, user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        'SELECT id, title, content, created_at, updated_at FROM notes WHERE id = %s AND user_id = %s',
        (note_id, user_id),
    )
    row = cursor.fetchone()
    conn.close()
    return row


def add_note(user_id, title, content=None):
    conn = _connect()
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute(
        'INSERT INTO notes (user_id, title, content, created_at, updated_at) VALUES (%s, %s, %s, %s, %s)',
        (user_id, title, content or None, now, now),
    )
    note_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return note_id


def update_note(note_id, user_id, title, content=None):
    conn = _connect()
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute(
        '''UPDATE notes SET title = %s, content = %s, updated_at = %s
           WHERE id = %s AND user_id = %s''',
        (title, content or None, now, note_id, user_id),
    )
    ok = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return ok


def delete_note(note_id, user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM notes WHERE id = %s AND user_id = %s', (note_id, user_id))
    conn.commit()
    conn.close()


# --- Calendar ---

def get_calendar_tasks(user_id, range_start, range_end):
    """Tasks with deadlines in [range_start, range_end) ISO strings."""
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        '''SELECT tasks.id, tasks.title, tasks.deadline, tasks.done, tasks.priority,
                  NULL AS group_id, NULL AS group_name, 'personal' AS source
           FROM tasks
           WHERE tasks.user_id = %s
             AND tasks.deadline IS NOT NULL
             AND tasks.deadline >= %s
             AND tasks.deadline < %s''',
        (user_id, range_start, range_end),
    )
    personal = cursor.fetchall()
    cursor.execute(
        '''SELECT group_tasks.id, group_tasks.title, group_tasks.deadline, group_tasks.done,
                  group_tasks.priority, `groups`.id, `groups`.name, 'group' AS source
           FROM group_tasks
           JOIN `groups` ON `groups`.id = group_tasks.group_id
           JOIN group_members ON group_members.group_id = `groups`.id
           WHERE group_members.user_id = %s
             AND group_tasks.deadline IS NOT NULL
             AND group_tasks.deadline >= %s
             AND group_tasks.deadline < %s''',
        (user_id, range_start, range_end),
    )
    group_rows = cursor.fetchall()
    conn.close()
    return personal + group_rows


def log_site_visit(user_id, login, path, action='view'):
    path = (path or '/')[:500]
    login = (login or '')[:32]
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO site_visits (user_id, login, path, action) VALUES (%s, %s, %s, %s)',
        (user_id, login, path, action),
    )
    conn.commit()
    conn.close()


def get_site_visits(limit=300, login_filter=None):
    conn = _connect()
    cursor = conn.cursor()
    if login_filter:
        cursor.execute(
            '''SELECT login, path, action, created_at
               FROM site_visits
               WHERE login = %s
               ORDER BY id DESC
               LIMIT %s''',
            (login_filter.strip(), int(limit)),
        )
    else:
        cursor.execute(
            '''SELECT login, path, action, created_at
               FROM site_visits
               ORDER BY id DESC
               LIMIT %s''',
            (int(limit),),
        )
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_site_visit_summary(days=30):
    conn = _connect()
    cursor = conn.cursor()
    since = (datetime.now() - timedelta(days=int(days))).isoformat()
    cursor.execute(
        '''SELECT login,
                  MAX(created_at) AS last_visit,
                  COUNT(*) AS visit_count
           FROM site_visits
           WHERE created_at >= %s
           GROUP BY login
           ORDER BY last_visit DESC''',
        (since,),
    )
    rows = cursor.fetchall()
    conn.close()
    return rows


# --- Site roles & admin ---

SITE_ROLES = ('user', 'admin')
REPORT_STATUSES = ('pending', 'reviewed', 'dismissed')


def get_user_site_role(user_row):
    if not user_row:
        return 'user'
    if len(user_row) > 8 and user_row[8]:
        return user_row[8]
    return 'user'


def is_user_banned(user_id):
    if not user_id:
        return False
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        'SELECT COALESCE(banned, 0) FROM users WHERE id = %s',
        (user_id,),
    )
    row = cursor.fetchone()
    conn.close()
    if not row:
        return False
    return int(row[0]) != 0


def is_admin(user_id):
    return get_user_site_role(get_user_by_id(user_id)) == 'admin'


def get_admin_user_ids():
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id FROM users WHERE site_role = 'admin' AND COALESCE(banned, 0) = 0"
    )
    rows = [row[0] for row in cursor.fetchall()]
    conn.close()
    return rows


def get_admin_stats():
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) FROM users')
    users_total = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM users WHERE COALESCE(banned, 0) = 1")
    users_banned = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM user_reports WHERE status = 'pending'")
    reports_pending = cursor.fetchone()[0]
    conn.close()
    return {
        'users_total': users_total,
        'users_banned': users_banned,
        'reports_pending': reports_pending,
    }


def get_all_users_admin():
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT users.id, users.login, users.email, users.site_role, users.banned,
               (SELECT COUNT(*) FROM user_reports ur
                WHERE ur.reported_user_id = users.id) AS report_count
        FROM users
        ORDER BY users.login
    ''')
    rows = cursor.fetchall()
    conn.close()
    return rows


def set_user_site_role(user_id, site_role):
    if site_role not in SITE_ROLES:
        return False
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET site_role = %s WHERE id = %s', (site_role, user_id))
    ok = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return ok


def set_user_banned(user_id, banned):
    if not user_id:
        return False
    flag = 1 if banned else 0
    conn = _connect()
    cursor = conn.cursor()
    try:
        cursor.execute(
            'UPDATE users SET banned = %s WHERE id = %s',
            (flag, user_id),
        )
        if cursor.rowcount == 0:
            conn.rollback()
            conn.close()
            return False
        cursor.execute(
            'SELECT COALESCE(banned, 0) FROM users WHERE id = %s',
            (user_id,),
        )
        row = cursor.fetchone()
        conn.commit()
        ok = bool(row and int(row[0]) == flag)
    except Exception:
        conn.rollback()
        ok = False
    conn.close()
    return ok


# --- User reports ---

def has_pending_report(reporter_id, reported_user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT 1 FROM user_reports
        WHERE reporter_id = %s AND reported_user_id = %s AND status = 'pending'
        LIMIT 1
    ''', (reporter_id, reported_user_id))
    found = cursor.fetchone() is not None
    conn.close()
    return found


def add_user_report(reporter_id, reported_user_id, reason, group_id=None):
    conn = _connect()
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute('''
        INSERT INTO user_reports
            (reporter_id, reported_user_id, group_id, reason, status, created_at)
        VALUES (%s, %s, %s, %s, 'pending', %s)
    ''', (reporter_id, reported_user_id, group_id, reason.strip(), now))
    report_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return report_id


def get_user_reports(status=None, limit=100):
    conn = _connect()
    cursor = conn.cursor()
    if status:
        cursor.execute('''
            SELECT user_reports.id, user_reports.reason, user_reports.status,
                   user_reports.created_at, user_reports.group_id,
                   user_reports.admin_note, user_reports.resolved_at,
                   reporter.login, reported.login, resolver.login,
                   user_reports.reporter_id, user_reports.reported_user_id
            FROM user_reports
            JOIN users reporter ON reporter.id = user_reports.reporter_id
            JOIN users reported ON reported.id = user_reports.reported_user_id
            LEFT JOIN users resolver ON resolver.id = user_reports.resolved_by
            WHERE user_reports.status = %s
            ORDER BY user_reports.id DESC
            LIMIT %s
        ''', (status, int(limit)))
    else:
        cursor.execute('''
            SELECT user_reports.id, user_reports.reason, user_reports.status,
                   user_reports.created_at, user_reports.group_id,
                   user_reports.admin_note, user_reports.resolved_at,
                   reporter.login, reported.login, resolver.login,
                   user_reports.reporter_id, user_reports.reported_user_id
            FROM user_reports
            JOIN users reporter ON reporter.id = user_reports.reporter_id
            JOIN users reported ON reported.id = user_reports.reported_user_id
            LEFT JOIN users resolver ON resolver.id = user_reports.resolved_by
            ORDER BY user_reports.id DESC
            LIMIT %s
        ''', (int(limit),))
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_pending_reports_count():
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM user_reports WHERE status = 'pending'")
    count = cursor.fetchone()[0]
    conn.close()
    return count


def update_report_status(report_id, status, admin_id=None, admin_note=None):
    if status not in REPORT_STATUSES:
        return False
    conn = _connect()
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute('''
        UPDATE user_reports
        SET status = %s, resolved_by = %s, admin_note = %s, resolved_at = %s
        WHERE id = %s
    ''', (status, admin_id, admin_note or None, now, report_id))
    ok = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return ok


def get_report(report_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT user_reports.id, user_reports.reason, user_reports.status,
               user_reports.created_at, user_reports.group_id,
               user_reports.admin_note, user_reports.resolved_at,
               reporter.login, reported.login, resolver.login,
               user_reports.reporter_id, user_reports.reported_user_id
        FROM user_reports
        JOIN users reporter ON reporter.id = user_reports.reporter_id
        JOIN users reported ON reported.id = user_reports.reported_user_id
        LEFT JOIN users resolver ON resolver.id = user_reports.resolved_by
        WHERE user_reports.id = %s
    ''', (report_id,))
    row = cursor.fetchone()
    conn.close()
    return row
