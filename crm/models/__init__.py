'''Import every model so Base.metadata is complete for Alembic autogenerate.'''
from __future__ import annotations

from crm.models.base import Base, CommonColumns
from crm.models.company import Company
from crm.models.membership import LIVE_MEMBERSHIP_PREDICATE, Membership

__all__ = ['Base', 'CommonColumns', 'Company', 'Membership', 'LIVE_MEMBERSHIP_PREDICATE']
