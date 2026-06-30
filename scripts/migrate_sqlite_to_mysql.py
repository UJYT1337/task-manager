#!/usr/bin/env python3
"""One-time migration: copy data from tasks.db (SQLite) to MySQL.

Usage (on server or locally with both DBs available):
  python scripts/migrate_sqlite_to_mysql.py

Requires MYSQL_* variables in .env (see .env.example).
"""

import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from db import connect

DB_PATH = os.path.join(ROOT, 'tasks.db')

TABLES = (
    'users',
    'groups',
    'tasks',
    'group_members',
    'group_tasks',
    'invites',
    'notifications',
    'group_messages',
    'password_reset_tokens',
    'task_history',
    'notes',
    'site_visits',
)


def _quote_table(name):
    if name == 'groups':
        return '`groups`'
    return name


def _quote_columns(table, columns):
    if table != 'notifications':
        return ', '.join(f'`{c}`' for c in columns)
    return ', '.join('`read`' if c == 'read' else f'`{c}`' for c in columns)


def migrate():
    if not os.path.isfile(DB_PATH):
        print(f'SQLite file not found: {DB_PATH}')
        return 1

    sqlite_conn = sqlite3.connect(DB_PATH)
    sqlite_conn.row_factory = sqlite3.Row
    mysql_conn = connect()
    mysql_cur = mysql_conn.cursor()

    try:
        mysql_cur.execute('SET FOREIGN_KEY_CHECKS = 0')
        for table in reversed(TABLES):
            mysql_cur.execute(f'DELETE FROM {_quote_table(table)}')

        for table in TABLES:
            rows = sqlite_conn.execute(f'SELECT * FROM {table}').fetchall()
            if not rows:
                print(f'  {table}: 0 rows')
                continue
            columns = rows[0].keys()
            col_sql = _quote_columns(table, columns)
            placeholders = ', '.join(['%s'] * len(columns))
            sql = (
                f'INSERT INTO {_quote_table(table)} ({col_sql}) '
                f'VALUES ({placeholders})'
            )
            mysql_cur.executemany(sql, [tuple(row[c] for c in columns) for row in rows])
            print(f'  {table}: {len(rows)} rows')

        for table in TABLES:
            if table == 'group_members':
                continue
            mysql_cur.execute(
                f'SELECT COALESCE(MAX(id), 0) FROM {_quote_table(table)}'
            )
            max_id = mysql_cur.fetchone()[0]
            if max_id:
                mysql_cur.execute(
                    f'ALTER TABLE {_quote_table(table)} AUTO_INCREMENT = %s',
                    (max_id + 1,),
                )

        mysql_cur.execute('SET FOREIGN_KEY_CHECKS = 1')
        mysql_conn.commit()
        print('Migration OK.')
        return 0
    except Exception as exc:
        mysql_conn.rollback()
        print(f'Migration failed: {exc}')
        return 1
    finally:
        sqlite_conn.close()
        mysql_conn.close()


if __name__ == '__main__':
    from database import init_db

    print('Creating MySQL schema if needed...')
    init_db()
    print('Copying data from SQLite...')
    raise SystemExit(migrate())
