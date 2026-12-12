---
name: database-migrations-and-queries
description: Manages schema migrations safely and writes/optimizes SQL queries, transactions, ORMs, and performance (EXPLAIN, N+1, indexes, locking, pooling), plus backups and seeding. Use when writing or changing migrations, altering production tables, writing complex SQL, fixing slow queries, choosing isolation levels, using Prisma/TypeORM/SQLAlchemy/Drizzle/Hibernate, or planning data backfills.
---

# Database Migrations & Queries

## Migration discipline
- **Every schema change is a versioned migration file in source control** (Prisma Migrate, Drizzle Kit, Flyway, Liquibase, Alembic, Knex, Rails/Django migrations). Never edit the DB by hand; never edit an applied migration; create a new one.
- Migrations are small, single-purpose, ordered, and reviewed like code. Include `down`/rollback where feasible (or a documented forward-fix plan).
- Run migrations in CI against a fresh DB and against a copy of the previous schema; run automatically as a deploy step *before* the new code starts.
- Keep seed data (reference data) separate from fixtures (test data).

## Zero-downtime changes (expand -> migrate -> contract)
Application and schema deploy independently, so old and new code must both work during rollout.
- **Add column:** add as nullable (or with a constant default; on older PG large-table defaults rewrite), deploy code writing it, backfill in batches, then add `NOT NULL`.
- **Rename/change type:** add new column -> dual-write -> backfill -> switch reads -> drop old in a later release.
- **Drop column/table:** stop using it in code first, deploy, drop in a later migration.
- **Add index:** Postgres `CREATE INDEX CONCURRENTLY` (outside a transaction); MySQL online DDL.
- **Add constraint/FK:** `NOT VALID` then `VALIDATE CONSTRAINT` to avoid long locks.
- **Backfills:** batched (e.g., 1-10k rows), throttled, resumable, idempotent; never one giant `UPDATE`.
- Set `lock_timeout`/`statement_timeout` for DDL; avoid long transactions; take a backup/snapshot before risky changes.

## Writing good SQL
- Select explicit columns (no `SELECT *` in app code). Always parameterize.
- Use `JOIN`s over many round-trips; `EXISTS` over `IN` for large subqueries; CTEs for readability (materialization rules differ by version); window functions for ranking/running totals; `UPSERT` (`INSERT ... ON CONFLICT`) for idempotent writes; `RETURNING` to avoid re-reads.
- Keyset (cursor) pagination: `WHERE (created_at, id) < ($1, $2) ORDER BY created_at DESC, id DESC LIMIT 50` instead of large `OFFSET`.
- Avoid functions on indexed columns in `WHERE` (`WHERE lower(email)=...` needs an expression index), leading-wildcard `LIKE '%x'`, implicit casts, and `OR` chains that defeat indexes.
- Aggregate in the DB, not the application.

## Query performance workflow
1. Measure first: slow query log / `pg_stat_statements`.
2. `EXPLAIN (ANALYZE, BUFFERS)`; look for sequential scans on big tables, wrong row estimates, sorts spilling to disk, nested loops over large sets.
3. Fix in order: query shape -> missing/misordered index -> statistics (`ANALYZE`) -> schema (denormalize/partition) -> caching -> read replica.
4. Verify with production-like data volume; re-measure.

## ORM usage
- ORMs are for productivity; know the SQL they emit. Log queries in dev.
- **Kill N+1:** eager-load (`include`, `joinedload`, `select_related/prefetch_related`, `JOIN FETCH`) or batch (DataLoader).
- Use raw SQL/query builder for complex reports. Keep entities out of API responses (map to DTOs).
- Use transactions explicitly for multi-write operations.

## Transactions & concurrency
- ACID transaction per business operation; short and free of external calls.
- Default Read Committed; use `SERIALIZABLE`/retry on serialization failure for critical invariants; `SELECT ... FOR UPDATE` (`SKIP LOCKED` for job queues) for row claims; optimistic locking with a `version` column for edit conflicts.
- Prevent deadlocks by acquiring locks in consistent order; retry on deadlock.
- Money/inventory: rely on constraints + atomic updates (`UPDATE ... SET stock = stock - 1 WHERE stock > 0`).

## Connections, backup, operations
- Use a **connection pool** (PgBouncer or app-level), sized to DB limits; serverless needs a pooler/proxy.
- **Backups:** automated daily + point-in-time recovery, encrypted, off-site, and **restore tested regularly**. Define RPO/RTO.
- Least-privilege DB roles: separate migration role (DDL) from app role (DML only).
- Monitor: connections, slow queries, locks, replication lag, disk, bloat/vacuum.

## Checklist
- [ ] Migration reviewed for locking and backward compatibility
- [ ] Rollback/forward-fix plan; backup taken for risky change
- [ ] New queries have EXPLAIN reviewed and indexes in place
- [ ] No N+1, no unbounded result sets
