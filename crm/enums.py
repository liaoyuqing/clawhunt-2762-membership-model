'''CRM domain enumerations shared by all CRM tables.

The tier and status vocabularies live here once. The membership table, the
opportunity table (a later ticket) and the HTTP layer import the same tuples,
so the database CHECK constraints, the Python enums and the Alembic
migrations cannot drift apart.
'''
from __future__ import annotations

from enum import Enum


class MembershipTier(str, Enum):
    '''Membership tier: flex / standard / premium / strategic.'''

    FLEX = 'flex'
    STANDARD = 'standard'
    PREMIUM = 'premium'
    STRATEGIC = 'strategic'


class MembershipStatus(str, Enum):
    '''Membership lifecycle status.

    pending    待生效
    active     生效中
    expiring   即将到期
    expired    已到期
    suspended  暂停
    terminated 提前终止
    '''

    PENDING = 'pending'
    ACTIVE = 'active'
    EXPIRING = 'expiring'
    EXPIRED = 'expired'
    SUSPENDED = 'suspended'
    TERMINATED = 'terminated'


TIER_VALUES: tuple[str, ...] = tuple(item.value for item in MembershipTier)
STATUS_VALUES: tuple[str, ...] = tuple(item.value for item in MembershipStatus)
TERMINATED_STATUS: str = MembershipStatus.TERMINATED.value


def _sql_literals(values: tuple[str, ...]) -> str:
    '''Render literals as a comma separated SQL list body.'''
    return ', '.join("'" + value + "'" for value in values)


TIER_SQL_IN: str = _sql_literals(TIER_VALUES)
STATUS_SQL_IN: str = _sql_literals(STATUS_VALUES)
