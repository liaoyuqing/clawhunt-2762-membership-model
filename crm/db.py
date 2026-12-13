'''Engine factory. Connection settings come from environment variables only.

No DSN, password or host is ever stored in the repository. The service reads
DATABASE_URL (SQLAlchemy URL, psycopg driver); tests read TEST_DATABASE_URL
first and fall back to DATABASE_URL.
'''
from __future__ import annotations

import os
import re

from sqlalchemy import Engine, create_engine


def database_url() -> str:
    '''Return the configured SQLAlchemy URL or raise a clear error.'''
    for name in ('DATABASE_URL', 'CRM_DATABASE_URL'):
        value = os.environ.get(name, '').strip()
        if value:
            return value
    raise RuntimeError('DATABASE_URL is not set')


def mask_dsn(url: str) -> str:
    '''Strip credentials and host from a DSN before logging it.'''
    if '://' in url:
        scheme = url.split('://', 1)[0]
        return scheme + '://***@***/***'
    return '***'


def create_db_engine(url: str | None = None, **kwargs) -> Engine:
    '''Create an engine with a conservative default pool configuration.'''
    return create_engine(url or database_url(), pool_pre_ping=True, future=True, **kwargs)


def dsn_has_password(url: str) -> bool:
    '''True when the URL carries an inline password (useful for config checks).'''
    return bool(re.search(r'://[^/:@]+:[^@]+@', url))
