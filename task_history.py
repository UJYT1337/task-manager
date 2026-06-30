"""Task change history — diffing and formatting."""

import json

from i18n import t

TRACKED_FIELDS = ('title', 'description', 'deadline', 'priority', 'remind_minutes')


def task_snapshot_from_row(row, is_group=False):
    if not row:
        return {}
    return {
        'title': row[1],
        'description': (row[8] if len(row) > 8 and row[8] else '') or '',
        'deadline': row[3] or '',
        'priority': row[4] or 'normal',
        'remind_minutes': row[6] if len(row) > 6 and row[6] is not None else '',
    }


def task_snapshot_from_form(title, deadline, priority, remind_minutes, description):
    return {
        'title': title,
        'description': description or '',
        'deadline': deadline or '',
        'priority': priority or 'normal',
        'remind_minutes': remind_minutes if remind_minutes is not None else '',
    }


def diff_task_snapshots(old, new):
    changes = {}
    for field in TRACKED_FIELDS:
        old_val = old.get(field, '')
        new_val = new.get(field, '')
        if str(old_val) != str(new_val):
            changes[field] = {'old': old_val, 'new': new_val}
    return changes


def format_history_entry(entry, lang='ru'):
    """entry: dict with action, details, user_login, created_at."""
    action = entry.get('action')
    login = entry.get('user_login') or '?'
    when = entry.get('created_at', '')[:16].replace('T', ' ')

    if action == 'created':
        text = t('history.created', lang)
    elif action == 'completed':
        text = t('history.completed', lang)
    elif action == 'deleted':
        text = t('history.deleted', lang)
    elif action == 'updated':
        details = entry.get('details') or {}
        if isinstance(details, str):
            try:
                details = json.loads(details)
            except (json.JSONDecodeError, TypeError):
                details = {}
        parts = []
        for field, vals in details.items():
            key = f'history.field.{field}'
            old_v = _display_field(field, vals.get('old', ''), lang)
            new_v = _display_field(field, vals.get('new', ''), lang)
            parts.append(t(key, lang, old=old_v, new=new_v))
        text = t('history.updated', lang, changes='; '.join(parts) if parts else '—')
    else:
        text = action or '—'

    return t('history.line', lang, user=login, when=when, action=text)


def _display_field(field, value, lang):
    if value in ('', None):
        return t('history.empty', lang)
    if field == 'priority':
        return t(f'priority.{value}', lang)
    if field == 'remind_minutes' and value != '':
        try:
            return t(f'remind.short.{int(value)}', lang)
        except (ValueError, TypeError):
            pass
    return str(value)
