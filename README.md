# crm membership model and migration

Membership contract periods for the S2 CRM schema: one `crm_membership` table,
Alembic migrations for it, and a PostgreSQL exclusion constraint that keeps the
date ranges of *live* memberships of the same company from overlapping.

## What the schema enforces

| Rule | Object |
| --- | --- |
| `end_date >= start_date` | `ck_crm_membership_date_order` |
| tier is one of flex/standard/premium/strategic | `ck_crm_membership_tier` |
| status is one of pending/active/expiring/expired/suspended/terminated | `ck_crm_membership_status` |
| `seat_count >= 0`, `annual_fee_fen >= 0` | `ck_crm_membership_seat_count_nonneg`, `ck_crm_membership_annual_fee_fen_nonneg` |
| no overlapping live periods per company | `ex_crm_membership_company_period` |
| unknown company, self reference to a missing row | `fk_crm_membership_company`, `fk_crm_membership_renewal_of`, `fk_crm_membership_merged_into` |

The exclusion constraint is declared on the model with `ExcludeConstraint` and
created by the migration with the same SQL text:

```sql
ALTER TABLE crm_membership ADD CONSTRAINT ex_crm_membership_company_period
  EXCLUDE USING gist (
    company_id WITH =,
    daterange(start_date, end_date, '[]') WITH &&
  )
  WHERE (deleted_at IS NULL AND status <> 'terminated');
```

Notes on the design:

* The range is inclusive on both ends (`'[]'`), so `2024-01-01..2024-06-30` and
  `2024-06-30..2024-12-31` do overlap. A successor period has to start the day
  after the previous `end_date`.
* The predicate keeps terminated rows and soft-deleted rows out of the check.
  A cancelled contract therefore frees its period for a re-issued one, and a
  soft-deleted duplicate does not block the real row.
* `company_id WITH =` is GiST equality on `uuid`, which PostgreSQL only knows
  through `btree_gist`. The migration runs `CREATE EXTENSION IF NOT EXISTS
  btree_gist` first.
* `contract_id` is a plain column without a foreign key; the contract table and
  its FK arrive with a later ticket. A schema test guards that assumption.
* `downgrade()` drops the three indexes and the table but deliberately leaves
  `btree_gist` installed: the extension may be shared with other schemas in the
  same database, and dropping it would break their constraints. It is a
  database-level object, not part of this table.

## Requirements

* PostgreSQL 16 with the `btree_gist` contrib extension available.
  `SELECT * FROM pg_available_extensions WHERE name = 'btree_gist';` must
  return a row. Stock packages ship it; source builds need
  `make -C contrib/btree_gist install` in the build tree.
* Python 3.11 with the pins in `requirements.txt`
  (SQLAlchemy 2.0.36, Alembic 1.14.0, psycopg 3.2.3, pytest 8.3.4).

```bash
python -m venv .venv
. .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Running the migration

Connection settings come from the environment only; no DSN is stored in the
repository. `alembic.ini` leaves `sqlalchemy.url` empty and `alembic/env.py`
reads, in order, `ALEMBIC_DATABASE_URL`, `DATABASE_URL`.

```bash
export DATABASE_URL='postgresql+psycopg://crm_app@db.example.com:5432/crm'
python -m alembic upgrade head
python -m alembic current        # 0002_crm_membership (head)
python -m alembic check          # No new upgrade operations detected.
python -m alembic downgrade base # drops both tables
```

`alembic check` must stay silent about new operations: the exclusion constraint
is written identically on the model and in the migration, so autogenerate does
not try to re-create or drop it.

## Tests

The suite talks to a real PostgreSQL 16 instance in an isolated schema-less
database of its own. It is destructive: it runs `alembic upgrade head` and
`TRUNCATE crm_membership, crm_company` before each test, and every test rolls
back. Point it at a scratch database, never at a shared one.

```bash
export TEST_DATABASE_URL='postgresql+psycopg://crm_app@db.example.com:5432/crm_test'
python -m pytest -v
```

| File | Covers |
| --- | --- |
| `tests/test_membership_constraints.py` | overlap rejected, adjacent day accepted, shared boundary day rejected, terminated/soft-deleted rows free the period, reactivation conflicts again, pending rows still block, different companies may overlap, date order and numeric/domain CHECKs, self references |
| `tests/test_migrations.py` | upgrade/downgrade round trip, `alembic check` drift, constraint and column shape from the catalog, `contract_id` still without an FK |

Tests that expect a constraint violation read the constraint name from
`psycopg.errors` diagnostics, so an accidental different error does not pass.

## Layout

```text
crm/enums.py                     tier and status value lists, shared with the CHECKs
crm/db.py                        engine factory and DSN masking
crm/models/base.py               declarative base and common columns
crm/models/company.py            crm_company (minimal parent table)
crm/models/membership.py         crm_membership, all constraints
alembic/versions/0001_create_crm_company.py
alembic/versions/0002_create_crm_membership.py
scripts/env_report.py            prints versions, server version, extension state
scripts/inspect_schema.py        prints alembic version, columns, constraints, indexes
tests/                           pytest suite described above
evidence/                        captured output of the commands quoted in the delivery note
```

## Evidence

`evidence/01-environment.log` through `evidence/06-pytest.log` are the raw
outputs of the migration round trip, the drift check, the schema dump and the
test run against PostgreSQL 16.16.