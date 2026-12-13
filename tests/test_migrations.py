'''AC1: the migration chain round-trips and autogenerate reports zero drift.'''
from __future__ import annotations

import pytest
from sqlalchemy import text

import helpers

HEAD = '0002_crm_membership'


def _version(conn) -> str | None:
    return conn.execute(text('SELECT version_num FROM alembic_version')).scalar_one_or_none()


def test_upgrade_downgrade_roundtrip(alembic, engine):
    alembic('upgrade', 'head')
    alembic('downgrade', 'base')
    with engine.connect() as conn:
        assert helpers.table_exists(conn, 'crm_membership') is False
        assert helpers.table_exists(conn, 'crm_company') is False
        assert _version(conn) is None

    alembic('upgrade', 'head')
    with engine.connect() as conn:
        assert helpers.table_exists(conn, 'crm_membership') is True
        assert helpers.table_exists(conn, 'crm_company') is True
        assert _version(conn) == HEAD

    alembic('downgrade', '-1')
    with engine.connect() as conn:
        assert helpers.table_exists(conn, 'crm_membership') is False
        assert helpers.table_exists(conn, 'crm_company') is True
        assert _version(conn) == '0001_crm_company'

    alembic('upgrade', 'head')
    with engine.connect() as conn:
        assert helpers.table_exists(conn, 'crm_membership') is True
        assert _version(conn) == HEAD


def test_alembic_check_has_no_drift(alembic):
    heads = alembic('heads')
    assert HEAD in heads.stdout
    alembic('upgrade', 'head')
    checked = alembic('check')
    assert 'No new upgrade operations detected' in checked.stdout + checked.stderr


def test_schema_matches_the_specification(alembic, engine):
    alembic('upgrade', 'head')
    with engine.connect() as conn:
        extension = conn.execute(
            text("SELECT extversion FROM pg_extension WHERE extname='btree_gist'")
        ).scalar_one_or_none()
        assert extension, 'btree_gist must be installed'

        exclusion = conn.execute(text(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conname='ex_crm_membership_company_period'"
        )).scalar_one_or_none()
        assert exclusion is not None
        assert 'EXCLUDE USING gist' in exclusion
        assert 'daterange(start_date, end_date,' in exclusion
        assert 'deleted_at IS NULL' in exclusion
        assert "'terminated'" in exclusion
        assert 'status' in exclusion

        columns = {
            row[0]: (row[1], row[2])
            for row in conn.execute(text(
                'SELECT column_name, data_type, is_nullable FROM information_schema.columns '
                "WHERE table_name='crm_membership'"
            )).all()
        }
        assert columns['company_id'] == ('uuid', 'NO')
        assert columns['tier'] == ('character varying', 'NO')
        assert columns['start_date'] == ('date', 'NO')
        assert columns['end_date'] == ('date', 'NO')
        assert columns['status'] == ('character varying', 'NO')
        assert columns['seat_count'] == ('integer', 'NO')
        assert columns['annual_fee_fen'] == ('bigint', 'NO')
        assert columns['contract_id'] == ('uuid', 'YES')
        assert columns['renewal_of_id'] == ('uuid', 'YES')
        assert columns['terminated_at'] == ('timestamp with time zone', 'YES')
        assert columns['terminate_reason'] == ('character varying', 'YES')
        assert columns['merged_into_id'] == ('uuid', 'YES')

        status_default = conn.execute(text(
            'SELECT column_default FROM information_schema.columns '
            "WHERE table_name='crm_membership' AND column_name='status'"
        )).scalar_one()
        assert 'pending' in status_default

        indexes = {
            row[0]
            for row in conn.execute(text(
                "SELECT indexname FROM pg_indexes WHERE tablename='crm_membership'"
            )).all()
        }
        assert {
            'ix_crm_membership_org_site_status',
            'ix_crm_membership_org_end_date',
            'ix_crm_membership_org_company',
        } <= indexes

        foreign_keys = {
            row[0]: row[1]
            for row in conn.execute(text(
                'SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint '
                "WHERE conrelid='crm_membership'::regclass AND contype='f'"
            )).all()
        }
        assert sorted(foreign_keys) == [
            'fk_crm_membership_company',
            'fk_crm_membership_merged_into',
            'fk_crm_membership_renewal_of',
        ]
        assert 'FOREIGN KEY (company_id) REFERENCES crm_company(id)' in foreign_keys['fk_crm_membership_company']

        check_names = {
            row[0]
            for row in conn.execute(text(
                'SELECT conname FROM pg_constraint '
                "WHERE conrelid='crm_membership'::regclass AND contype='c'"
            )).all()
        }
        assert {
            'ck_crm_membership_date_order',
            'ck_crm_membership_seat_count_nonneg',
            'ck_crm_membership_annual_fee_fen_nonneg',
            'ck_crm_membership_tier',
            'ck_crm_membership_status',
        } <= check_names


def test_contract_id_has_no_foreign_key_yet(alembic, engine):
    '''contract_id stays a plain column until the contract table migration.'''
    alembic('upgrade', 'head')
    with engine.connect() as conn:
        fk_defs = [
            row[0]
            for row in conn.execute(text(
                'SELECT pg_get_constraintdef(oid) FROM pg_constraint '
                "WHERE conrelid='crm_membership'::regclass AND contype='f'"
            )).all()
        ]
        assert not any('contract_id' in item for item in fk_defs)
