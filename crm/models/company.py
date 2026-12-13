'''Minimal crm_company table.

Company master data belongs to another ticket; this baseline table exists so
that crm_membership.company_id can be a real foreign key in this ticket and
so that the migration chain is self-contained. Only the fields needed by the
membership model plus the unified columns are declared.
'''
from __future__ import annotations

from sqlalchemy import Index, String
from sqlalchemy.orm import Mapped, mapped_column

from crm.models.base import Base, CommonColumns


class Company(Base, CommonColumns):
    '''A member company (minimal baseline).'''

    __tablename__ = 'crm_company'
    __table_args__ = (Index('ix_crm_company_org_name', 'org_id', 'name'),)

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    unified_credit_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
