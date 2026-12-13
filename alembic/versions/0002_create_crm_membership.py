'''create crm_membership with the same-company period exclusion constraint

The exclusion constraint needs GiST equality on uuid, hence btree_gist.
The partial predicate keeps terminated and soft-deleted rows out of the
overlap check so a re-issued contract can reuse a period.

Revision ID: 0002_crm_membership
Revises: 0001_crm_company
Create Date: 2026-12-12 09:30:00
'''
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = '0002_crm_membership'
down_revision = '0001_crm_company'
branch_labels = None
depends_on = None

EXCLUDE_SQL = (
    'ALTER TABLE crm_membership ADD CONSTRAINT ex_crm_membership_company_period '
    "EXCLUDE USING gist (company_id WITH =, daterange(start_date, end_date, '[]') WITH &&) "
    "WHERE (deleted_at IS NULL AND status <> 'terminated')"
)


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS btree_gist')
    op.create_table(
        'crm_membership',
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('org_id', sa.Uuid(), nullable=False),
        sa.Column('site_id', sa.Uuid(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('created_by', sa.Uuid(), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('tier', sa.String(length=20), nullable=False),
        sa.Column('start_date', sa.Date(), nullable=False),
        sa.Column('end_date', sa.Date(), nullable=False),
        sa.Column('status', sa.String(length=20), server_default=sa.text("'pending'"), nullable=False),
        sa.Column('seat_count', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('annual_fee_fen', sa.BigInteger(), server_default=sa.text('0'), nullable=False),
        sa.Column('contract_id', sa.Uuid(), nullable=True, comment='FK added by the contract table migration'),
        sa.Column('renewal_of_id', sa.Uuid(), nullable=True),
        sa.Column('terminated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('terminate_reason', sa.String(length=200), nullable=True),
        sa.Column('merged_into_id', sa.Uuid(), nullable=True),
        sa.PrimaryKeyConstraint('id', name='crm_membership_pkey'),
        sa.ForeignKeyConstraint(['company_id'], ['crm_company.id'], name='fk_crm_membership_company', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['renewal_of_id'], ['crm_membership.id'], name='fk_crm_membership_renewal_of', ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['merged_into_id'], ['crm_membership.id'], name='fk_crm_membership_merged_into', ondelete='SET NULL'),
        sa.CheckConstraint('end_date >= start_date', name='ck_crm_membership_date_order'),
        sa.CheckConstraint('seat_count >= 0', name='ck_crm_membership_seat_count_nonneg'),
        sa.CheckConstraint('annual_fee_fen >= 0', name='ck_crm_membership_annual_fee_fen_nonneg'),
        sa.CheckConstraint("tier IN ('flex', 'standard', 'premium', 'strategic')", name='ck_crm_membership_tier'),
        sa.CheckConstraint("status IN ('pending', 'active', 'expiring', 'expired', 'suspended', 'terminated')", name='ck_crm_membership_status'),
    )
    op.create_index('ix_crm_membership_org_site_status', 'crm_membership', ['org_id', 'site_id', 'status'], unique=False)
    op.create_index('ix_crm_membership_org_end_date', 'crm_membership', ['org_id', 'end_date'], unique=False)
    op.create_index('ix_crm_membership_org_company', 'crm_membership', ['org_id', 'company_id'], unique=False)
    op.execute(EXCLUDE_SQL)


def downgrade() -> None:
    op.drop_index('ix_crm_membership_org_company', table_name='crm_membership')
    op.drop_index('ix_crm_membership_org_end_date', table_name='crm_membership')
    op.drop_index('ix_crm_membership_org_site_status', table_name='crm_membership')
    op.drop_table('crm_membership')
