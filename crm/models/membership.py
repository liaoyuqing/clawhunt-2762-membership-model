'''crm_membership: membership contract periods per company.

Business rules encoded here:

* a membership covers an inclusive date range [start_date, end_date];
* two *live* memberships of the same company may not overlap. Live means
  deleted_at IS NULL AND status <> 'terminated'. This is enforced by a
  PostgreSQL exclusion constraint on a GiST index, which needs btree_gist
  for the uuid equality part. The constraint is declared on the model with
  ExcludeConstraint so that the table definition and the migration stay in
  sync and autogenerate reports no drift;
* contract_id is a plain column for now: the contract table and its foreign
  key arrive with a later ticket;
* renewal_of_id and merged_into_id are self references.
'''
from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import BigInteger, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, Uuid, text
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from crm.enums import STATUS_SQL_IN, TERMINATED_STATUS, TIER_SQL_IN
from crm.models.base import Base, CommonColumns

LIVE_MEMBERSHIP_PREDICATE = (
    'deleted_at IS NULL AND status <> ' + "'" + TERMINATED_STATUS + "'"
)


class Membership(Base, CommonColumns):
    '''One membership period of one company.'''

    __tablename__ = 'crm_membership'
    __table_args__ = (
        CheckConstraint('end_date >= start_date', name='ck_crm_membership_date_order'),
        CheckConstraint('seat_count >= 0', name='ck_crm_membership_seat_count_nonneg'),
        CheckConstraint('annual_fee_fen >= 0', name='ck_crm_membership_annual_fee_fen_nonneg'),
        CheckConstraint('tier IN (' + TIER_SQL_IN + ')', name='ck_crm_membership_tier'),
        CheckConstraint('status IN (' + STATUS_SQL_IN + ')', name='ck_crm_membership_status'),
        ExcludeConstraint(
            ('company_id', '='),
            (text("daterange(start_date, end_date, '[]')"), '&&'),
            name='ex_crm_membership_company_period',
            using='gist',
            where=text(LIVE_MEMBERSHIP_PREDICATE),
        ),
        Index('ix_crm_membership_org_site_status', 'org_id', 'site_id', 'status'),
        Index('ix_crm_membership_org_end_date', 'org_id', 'end_date'),
        Index('ix_crm_membership_org_company', 'org_id', 'company_id'),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(),
        ForeignKey(
            'crm_company.id',
            name='fk_crm_membership_company',
            ondelete='RESTRICT',
        ),
        nullable=False,
    )
    tier: Mapped[str] = mapped_column(String(20), nullable=False)
    start_date: Mapped[dt.date] = mapped_column(Date(), nullable=False)
    end_date: Mapped[dt.date] = mapped_column(Date(), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'pending'")
    )
    seat_count: Mapped[int] = mapped_column(
        Integer(), nullable=False, server_default=text('0')
    )
    annual_fee_fen: Mapped[int] = mapped_column(
        BigInteger(), nullable=False, server_default=text('0')
    )
    contract_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(), nullable=True, comment='FK added by the contract table migration'
    )
    renewal_of_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(),
        ForeignKey(
            'crm_membership.id',
            name='fk_crm_membership_renewal_of',
            ondelete='SET NULL',
        ),
        nullable=True,
    )
    terminated_at: Mapped[dt.datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    terminate_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    merged_into_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(),
        ForeignKey(
            'crm_membership.id',
            name='fk_crm_membership_merged_into',
            ondelete='SET NULL',
        ),
        nullable=True,
    )
