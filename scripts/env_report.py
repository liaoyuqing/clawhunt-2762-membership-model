'''Print the environment facts quoted in the delivery report.

Usage: DATABASE_URL=... python scripts/env_report.py
The DSN is masked; no credential, host or database name is printed.
'''
from __future__ import annotations

import os
import platform
import sys

import alembic
import psycopg
import sqlalchemy
from sqlalchemy import create_engine, text


def mask(url: str) -> str:
    if '://' in url:
        return url.split('://', 1)[0] + '://***@***/***'
    return '***'


def main() -> int:
    url = os.environ.get('DATABASE_URL') or os.environ.get('TEST_DATABASE_URL') or ''
    print('python=' + platform.python_version())
    print('platform=' + sys.platform)
    print('sqlalchemy=' + sqlalchemy.__version__)
    print('alembic=' + alembic.__version__)
    print('psycopg=' + psycopg.__version__)
    if not url:
        print('database=not configured')
        return 1
    print('dsn=' + mask(url))
    engine = create_engine(url, pool_pre_ping=True)
    with engine.connect() as conn:
        print('server_version=' + conn.execute(text('SHOW server_version')).scalar_one())
        print('server_version_num=' + conn.execute(text('SHOW server_version_num')).scalar_one())
        print('database=' + conn.execute(text('SELECT current_database()')).scalar_one())
        print('user=' + conn.execute(text('SELECT current_user')).scalar_one())
        installed = dict(conn.execute(text('SELECT extname, extversion FROM pg_extension')).all())
        print('extension_btree_gist=' + str(installed.get('btree_gist', 'absent')))
        print('extension_vector=' + str(installed.get('vector', 'absent')))
        print('btree_gist_available=' + str(conn.execute(text("SELECT count(*) FROM pg_available_extensions WHERE name='btree_gist'")).scalar_one()))
    engine.dispose()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
