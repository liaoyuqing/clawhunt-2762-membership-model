'''Shared fixtures for the membership model test-suite.

The ticket's core rule is a PostgreSQL exclusion constraint, so the tests
need a real PostgreSQL 16 server (btree_gist + GiST). The DSN is read from
TEST_DATABASE_URL (preferred) or DATABASE_URL and is never written to the
repository. Tests are skipped when neither variable is set.
'''
from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys

import pytest
from sqlalchemy import create_engine, text

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
HEAD_REVISION = '0002_crm_membership'


def read_database_url() -> str:
    for name in ('TEST_DATABASE_URL', 'DATABASE_URL'):
        value = os.environ.get(name, '').strip()
        if value:
            return value
    return ''


def mask_dsn(url: str) -> str:
    '''Keep the dialect, drop user, password, host, port and database.'''
    if '://' in url:
        return url.split('://', 1)[0] + '://***@***/***'
    return '***'


def run_alembic(database_url: str, *args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env['ALEMBIC_DATABASE_URL'] = database_url
    env.pop('DATABASE_URL', None)
    return subprocess.run(
        [sys.executable, '-m', 'alembic', *args],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        timeout=180,
    )


@pytest.fixture(scope='session')
def database_url() -> str:
    url = read_database_url()
    if not url:
        pytest.skip('TEST_DATABASE_URL / DATABASE_URL is not set; PostgreSQL is required')
    return url


@pytest.fixture(scope='session')
def engine(database_url):
    engine = create_engine(database_url, pool_pre_ping=True, future=True)
    with engine.connect() as conn:
        server = conn.execute(text('SHOW server_version')).scalar_one()
    if not str(server).startswith('16'):
        pytest.fail('PostgreSQL 16 is required, server reports ' + str(server))
    print('connected to PostgreSQL ' + str(server) + ' with DSN ' + mask_dsn(database_url))
    yield engine
    engine.dispose()


@pytest.fixture()
def alembic(database_url):
    def _run(*args: str) -> subprocess.CompletedProcess:
        result = run_alembic(database_url, *args)
        assert result.returncode == 0, 'alembic ' + ' '.join(args) + ' failed: ' + result.stdout + result.stderr
        return result
    return _run


@pytest.fixture()
def conn(engine, alembic):
    '''A connection inside a rolled back transaction, schema at head.'''
    alembic('upgrade', 'head')
    with engine.begin() as setup:
        setup.execute(text('TRUNCATE TABLE crm_membership, crm_company'))
    connection = engine.connect()
    transaction = connection.begin()
    try:
        yield connection
    finally:
        transaction.rollback()
        connection.close()
