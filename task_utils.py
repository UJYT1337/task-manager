"""Helpers for task rows and list filtering."""

PRIORITY_ORDER = {'high': 0, 'normal': 1, 'low': 2}


def personal_task_dict(row, creator_login=None):
    if not row:
        return None
    login = row[11] if len(row) > 11 else creator_login
    return {
        'id': row[0],
        'title': row[1],
        'done': bool(row[2]),
        'deadline': row[3],
        'priority': row[4] or 'normal',
        'user_id': row[5],
        'remind_minutes': row[6] if len(row) > 6 else None,
        'description': row[8] if len(row) > 8 and row[8] else '',
        'created_at': row[9] if len(row) > 9 else None,
        'completed_at': row[10] if len(row) > 10 else None,
        'creator_login': login,
        'completer_login': login if row[2] else None,
    }


def group_task_dict(row):
    """Row from get_group_tasks join query."""
    if not row:
        return None
    return {
        'id': row[0],
        'title': row[1],
        'done': bool(row[2]),
        'deadline': row[3],
        'priority': row[4] or 'normal',
        'group_id': row[5],
        'remind_minutes': row[6] if len(row) > 6 else None,
        'description': row[8] if len(row) > 8 and row[8] else '',
        'created_by': row[9] if len(row) > 9 else None,
        'created_at': row[10] if len(row) > 10 else None,
        'completed_by': row[11] if len(row) > 11 else None,
        'completed_at': row[12] if len(row) > 12 else None,
        'creator_login': row[13] if len(row) > 13 else None,
        'completer_login': row[14] if len(row) > 14 else None,
    }


def note_dict(row):
    """Row from get_notes: id, title, content, created_at, updated_at."""
    raw = row[4] or row[3]
    label = ''
    if raw:
        try:
            from datetime import datetime
            dt = datetime.fromisoformat(str(raw).replace('Z', ''))
            label = dt.strftime('%d.%m.%Y %H:%M')
        except ValueError:
            label = str(raw)[:16].replace('T', ' ')
    return {
        'id': row[0],
        'title': row[1],
        'content': row[2] or '',
        'updated_label': label,
    }


def filter_sort_tasks(tasks, now_iso, q='', status='all', sort='deadline'):
    q = (q or '').strip().lower()
    result = []
    for task in tasks:
        if q and q not in task['title'].lower() and q not in (task.get('description') or '').lower():
            continue
        if status == 'active' and task['done']:
            continue
        if status == 'done' and not task['done']:
            continue
        if status == 'overdue':
            if task['done'] or not task['deadline'] or task['deadline'] >= now_iso:
                continue
        result.append(task)

    def sort_key(task):
        if sort == 'priority':
            return (PRIORITY_ORDER.get(task['priority'], 9), task['title'].lower())
        if sort == 'title':
            return (task['title'].lower(),)
        if sort == 'created':
            return (task.get('created_at') or '',)
        # deadline default: overdue first, then by deadline, no deadline last
        if task['done']:
            return (2, task.get('completed_at') or '', task['title'].lower())
        if not task['deadline']:
            return (1, '9999', task['title'].lower())
        overdue = task['deadline'] < now_iso
        return (0 if overdue else 0.5, task['deadline'], task['title'].lower())

    result.sort(key=sort_key)
    return result


def tasks_list_revision(tasks):
    """Stable hash for polling — any task change bumps the revision."""
    import hashlib
    import json

    snap = [
        (
            t['id'],
            t['done'],
            t['title'],
            t.get('deadline'),
            t.get('priority'),
            t.get('description') or '',
            t.get('completer_login'),
            t.get('creator_login'),
        )
        for t in tasks
    ]
    raw = json.dumps(snap, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]
