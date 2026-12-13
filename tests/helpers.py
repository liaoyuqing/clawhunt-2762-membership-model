'''Insert helpers and assertion utilities used by the tests.'''
from __future__ import annotations

import datetime as dt
import re
import uuid

from sqlalchemy import insert, text
from sqlalchemy.exc import IntegrityError

from crm.models import Membership

ORG_A = uuid.UUID('6f1c2a44-0d0b-4c66-9c2f-6c0c3f2a1b01')
ORG_B = uuid.UUID('6f1c2a44-0d0b-4c66-9c2f-6c0c3f2a1b02')


def new_company(conn, org_id: uuid.UUID = ORG_A, name: str = 'Fictional Member Ltd') -> uuid.UUID:
    company_id = uuid.uuid4()
    conn.execute(
        text('INSERT INTO crm_company (id, org_id, name) VALUES (:id, :org_id, :name)'),
        {'id': company_id, 'org_id': org_id, 'name': name},
    )
    return company_id


def add_membership(
    conn,
    company_id: uuid.UUID,
    start_date: dt.date,
    end_date: dt.date,
    *,
    org_id: uuid.UUID = ORG_A,
    tier: str = 'standard',
    status: str = 'active',
    seat_count: int = 1,
    annual_fee_fen: int = 1_200_000,
    **extra,
) -> uuid.UUID:
    '''Insert one membership inside a savepoint so a violation can be caught.'''
    membership_id = uuid.uuid4()
    values = {
        'id': membership_id,
        'org_id': org_id,
        'company_id': company_id,
        'tier': tier,
        'start_date': start_date,
        'end_date': end_date,
        'status': status,
        'seat_count': seat_count,
        'annual_fee_fen': annual_fee_fen,
    }
    values.update(extra)
    with conn.begin_nested():
        conn.execute(insert(Membership.__table__).values(**values))
    return membership_id


def constraint_name(exc: IntegrityError) -> str:
    diag = getattr(exc.orig, 'diag', None)
    name = getattr(diag, 'constraint_name', None) if diag is not None else None
    if name:
        return name
    match = re.search(r'constraint "([^"]+)"', str(exc.orig))
    return match.group(1) if match else ''


def assert_constraint(exc: IntegrityError, expected: str) -> None:
    name = constraint_name(exc)
    assert name == expected, 'expected constraint ' + expected + ', got ' + repr(name) + ' from ' + str(exc.orig)


def table_exists(conn, name: str) -> bool:
    return bool(conn.execute(text('SELECT to_regclass(:name) IS NOT NULL'), {'name': name}).scalar_one())
