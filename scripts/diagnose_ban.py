#!/usr/bin/env python3
"""Check ban column and user ban flags. Run on server: python scripts/diagnose_ban.py"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from database import init_db, is_user_banned, get_all_users_admin


def main():
    print('Running init_db (applies migrations)...')
    init_db()
    print()
    print('Users:')
    for u in get_all_users_admin():
        uid, login, email, role, banned, reports = u
        print(
            f'  id={uid} login={login!r} role={role} '
            f'banned_db={banned} is_user_banned()={is_user_banned(uid)} reports={reports}'
        )


if __name__ == '__main__':
    main()
