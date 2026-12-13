'''Dump the migrated schema as machine readable evidence.

Usage: DATABASE_URL=... python scripts/inspect_schema.py
'''
from __future__ import annotations

import os

from sqlalchemy import create_engine, text


def main() -> int:
    url = os.environ.get('DATABASE_URL') or os.environ.get('TEST_DATABASE_URL')
    if not url:
        print('DATABASE_URL is not set')
        return 1
    engine = create_engine(url, pool_pre_ping=True)
    with engine.connect() as conn:
        version = conn.execute(text('SELECT version_num FROM alembic_version')).scalar_one_or_none()
        print('alembic_version=' + str(version))
        print('')
        print('[columns crm_membership]')
        rows = conn.execute(text(
            'SELECT column_name, data_type, is_nullable, column_default '
            'FROM information_schema.columns WHERE table_name = :t ORDER BY ordinal_position'
        ), {'t': 'crm_membership'}).all()
        for name, data_type, nullable, default in rows:
            print('  ' + name + ' | ' + data_type + ' | nullable=' + nullable + ' | default=' + str(default))
        print('')
        print('[constraints crm_membership]')
        rows = conn.execute(text(
            'SELECT conname, contype, pg_get_constraintdef(oid) FROM pg_constraint '
            "WHERE conrelid = 'crm_membership'::regclass ORDER BY conname"
        )).all()
        for name, kind, definition in rows:
            print('  ' + name + ' [' + kind + '] ' + definition)
        print('')
        print('[indexes crm_membership]')
        rows = conn.execute(text(
            'SELECT indexname, indexdef FROM pg_indexes WHERE tablename = :t ORDER BY indexname'
        ), {'t': 'crm_membership'}).all()
        for name, definition in rows:
            print('  ' + name + ' :: ' + definition)
        print('')
        print('[extensions]')
        rows = conn.execute(text('SELECT extname, extversion FROM pg_extension ORDER BY extname')).all()
        for name, version_num in rows:
            print('  ' + name + ' ' + version_num)
    engine.dispose()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
