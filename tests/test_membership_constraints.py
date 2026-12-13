'''Constraint tests: overlap exclusion, adjacency, terminated/soft-deleted rows,
the date-order CHECK and the domain CHECKs.
'''
from __future__ import annotations

import datetime as dt
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

import helpers

JAN_1 = dt.date(2026, 1, 1)
DEC_31 = dt.date(2026, 12, 31)


def test_same_company_overlap_rejected(conn):
    '''AC2 part 1: a second live membership overlapping in dates is rejected.'''
    company = helpers.new_company(conn)
    helpers.add_membership(conn, company, JAN_1, DEC_31)
    with pytest.raises(IntegrityError) as excinfo:
        helpers.add_membership(conn, company, dt.date(2026, 6, 1), dt.date(2027, 6, 1))
    helpers.assert_constraint(excinfo.value, 'ex_crm_membership_company_period')


def test_adjacent_period_allowed(conn):
    '''AC2 part 2: the day after the previous end_date starts a legal period.'''
    company = helpers.new_company(conn)
    helpers.add_membership(conn, company, JAN_1, DEC_31)
    helpers.add_membership(conn, company, dt.date(2027, 1, 1), dt.date(2027, 12, 31))
    total = conn.execute(text('SELECT count(*) FROM crm_membership')).scalar_one()
    assert total == 2


def test_shared_boundary_day_overlaps(conn):
    '''The range is inclusive on both ends, so a shared day is an overlap.'''
    company = helpers.new_company(conn)
    helpers.add_membership(conn, company, JAN_1, DEC_31)
    with pytest.raises(IntegrityError) as excinfo:
        helpers.add_membership(conn, company, DEC_31, dt.date(2027, 6, 30))
    helpers.assert_constraint(excinfo.value, 'ex_crm_membership_company_period')


def test_single_day_period_is_inclusive(conn):
    company = helpers.new_company(conn)
    helpers.add_membership(conn, company, dt.date(2026, 3, 1), dt.date(2026, 3, 1))
    with pytest.raises(IntegrityError) as excinfo:
        helpers.add_membership(conn, company, dt.date(2026, 3, 1), dt.date(2026, 3, 1))
    helpers.assert_constraint(excinfo.value, 'ex_crm_membership_company_period')


def test_terminated_membership_frees_the_period(conn):
    '''AC3 part 1: after termination the overlapping period can be inserted.'''
    company = helpers.new_company(conn)
    first = helpers.add_membership(conn, company, JAN_1, DEC_31)
    conn.execute(
        text("UPDATE crm_membership SET status='terminated', terminated_at=now(), terminate_reason='customer withdrew' WHERE id=:id"),
        {'id': first},
    )
    helpers.add_membership(conn, company, dt.date(2026, 6, 1), dt.date(2027, 6, 1))
    total = conn.execute(text('SELECT count(*) FROM crm_membership')).scalar_one()
    assert total == 2


def test_soft_deleted_membership_frees_the_period(conn):
    '''AC3 part 2: a soft-deleted row no longer blocks the period.'''
    company = helpers.new_company(conn)
    first = helpers.add_membership(conn, company, JAN_1, DEC_31)
    conn.execute(text('UPDATE crm_membership SET deleted_at=now() WHERE id=:id'), {'id': first})
    helpers.add_membership(conn, company, dt.date(2026, 6, 1), dt.date(2027, 6, 1))
    total = conn.execute(text('SELECT count(*) FROM crm_membership')).scalar_one()
    assert total == 2


def test_reactivating_terminated_membership_conflicts(conn):
    '''The predicate is bidirectional: un-terminating into an overlap fails.'''
    company = helpers.new_company(conn)
    first = helpers.add_membership(conn, company, JAN_1, DEC_31, status='terminated')
    helpers.add_membership(conn, company, dt.date(2026, 6, 1), dt.date(2027, 6, 1))
    with pytest.raises(IntegrityError) as excinfo:
        with conn.begin_nested():
            conn.execute(text("UPDATE crm_membership SET status='active' WHERE id=:id"), {'id': first})
    helpers.assert_constraint(excinfo.value, 'ex_crm_membership_company_period')


def test_pending_membership_still_blocks_overlap(conn):
    '''Only terminated rows are exempt; pending rows are protected too.'''
    company = helpers.new_company(conn)
    helpers.add_membership(conn, company, JAN_1, DEC_31, status='pending')
    with pytest.raises(IntegrityError) as excinfo:
        helpers.add_membership(conn, company, dt.date(2026, 6, 1), dt.date(2027, 6, 1))
    helpers.assert_constraint(excinfo.value, 'ex_crm_membership_company_period')


def test_different_companies_may_overlap(conn):
    first = helpers.new_company(conn, name='Fictional Alpha Ltd')
    second = helpers.new_company(conn, name='Fictional Beta Ltd')
    helpers.add_membership(conn, first, JAN_1, DEC_31)
    helpers.add_membership(conn, second, JAN_1, DEC_31)
    total = conn.execute(text('SELECT count(*) FROM crm_membership')).scalar_one()
    assert total == 2


def test_end_before_start_rejected(conn):
    '''AC4: the CHECK constraint rejects a reversed date range.'''
    company = helpers.new_company(conn)
    with pytest.raises(IntegrityError) as excinfo:
        helpers.add_membership(conn, company, dt.date(2026, 5, 1), dt.date(2026, 4, 30))
    helpers.assert_constraint(excinfo.value, 'ck_crm_membership_date_order')


def test_negative_numbers_rejected(conn):
    company = helpers.new_company(conn)
    with pytest.raises(IntegrityError) as excinfo:
        helpers.add_membership(conn, company, JAN_1, DEC_31, seat_count=-1)
    helpers.assert_constraint(excinfo.value, 'ck_crm_membership_seat_count_nonneg')
    with pytest.raises(IntegrityError) as excinfo:
        helpers.add_membership(conn, company, JAN_1, DEC_31, annual_fee_fen=-1)
    helpers.assert_constraint(excinfo.value, 'ck_crm_membership_annual_fee_fen_nonneg')


def test_unknown_tier_and_status_rejected(conn):
    company = helpers.new_company(conn)
    with pytest.raises(IntegrityError) as excinfo:
        helpers.add_membership(conn, company, JAN_1, DEC_31, tier='gold')
    helpers.assert_constraint(excinfo.value, 'ck_crm_membership_tier')
    with pytest.raises(IntegrityError) as excinfo:
        helpers.add_membership(conn, company, JAN_1, DEC_31, status='cancelled')
    helpers.assert_constraint(excinfo.value, 'ck_crm_membership_status')


def test_self_references_and_foreign_keys(conn):
    company = helpers.new_company(conn)
    base_id = helpers.add_membership(conn, company, JAN_1, DEC_31)
    renewal_id = helpers.add_membership(
        conn, company, dt.date(2027, 1, 1), dt.date(2027, 12, 31), renewal_of_id=base_id
    )
    merged_id = helpers.add_membership(
        conn, company, dt.date(2028, 1, 1), dt.date(2028, 12, 31), merged_into_id=base_id
    )
    rows = conn.execute(
        text('SELECT id, renewal_of_id, merged_into_id FROM crm_membership ORDER BY start_date')
    ).all()
    assert rows[0][0] == base_id
    assert rows[1][1] == base_id and rows[1][2] is None
    assert rows[2][2] == base_id and rows[2][1] is None
    with pytest.raises(IntegrityError) as excinfo:
        helpers.add_membership(conn, company, dt.date(2029, 1, 1), dt.date(2029, 12, 31), renewal_of_id=uuid.uuid4())
    helpers.assert_constraint(excinfo.value, 'fk_crm_membership_renewal_of')
