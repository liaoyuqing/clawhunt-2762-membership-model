'''Declarative base plus the columns every business table carries.

Unified columns required by the project convention: id (UUID), org_id,
site_id, created_at, created_by, updated_at and deleted_at (soft delete).
'''
from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import DateTime, Uuid, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    '''Declarative base for every CRM table.'''


class CommonColumns:
    '''Columns shared by CRM business tables (see project conventions).'''

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(), primary_key=True, server_default=text('gen_random_uuid()')
    )
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid(), nullable=False)
    site_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(), nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text('now()')
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(), nullable=True)
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text('now()')
    )
    deleted_at: Mapped[dt.datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
