'''create crm_company baseline table

Company master data is owned by another ticket; this minimal table exists so
that crm_membership.company_id can be a real foreign key in this ticket.

Revision ID: 0001_crm_company
Revises:
Create Date: 2026-12-12 09:00:00
'''
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = '0001_crm_company'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'crm_company',
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('org_id', sa.Uuid(), nullable=False),
        sa.Column('site_id', sa.Uuid(), nullable=True),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('unified_credit_code', sa.String(length=32), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('created_by', sa.Uuid(), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id', name='crm_company_pkey'),
    )
    op.create_index('ix_crm_company_org_name', 'crm_company', ['org_id', 'name'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_crm_company_org_name', table_name='crm_company')
    op.drop_table('crm_company')
