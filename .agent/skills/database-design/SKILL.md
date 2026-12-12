---
name: database-design
description: Designs relational (PostgreSQL/MySQL) and NoSQL schemas from requirements: entity modeling, ERDs, normalization, keys, constraints, relationships, data types, naming conventions, indexing, multi-tenancy, soft delete, auditing, and SQL vs NoSQL choice. Use whenever the user needs a data model, schema, tables, ERD, relationships, or asks "how should I store this".
---

# Database Design

Default to **PostgreSQL** unless constraints say otherwise. Choose by access pattern: relational for transactional/relational data (most apps), document store (MongoDB/DynamoDB) for flexible aggregates with simple access patterns, Redis for cache/ephemeral, search engine (Elasticsearch/OpenSearch/Meilisearch) for full-text, columnar warehouse for analytics. Polyglot only when justified.

## Process
1. **List entities, attributes, and relationships** from the PRD's nouns and use cases. List the top queries and writes the app must perform (access patterns) and expected volumes.
2. **Conceptual -> logical -> physical.** Produce an ERD in Mermaid (`erDiagram`) in `docs/erd.md`.
3. **Normalize to 3NF**, then denormalize deliberately only for measured read performance (and document why).
4. Add constraints, indexes, and migrations (see `database-migrations-and-queries`).

## Modeling rules
- **Primary keys:** every table has one. Use `uuid` (v7/ULID for index locality) or `bigint identity`. Don't expose sequential ids publicly when enumeration matters.
- **Relationships:** 1:N via foreign key on the "many" side; **M:N via a junction table** (with composite PK/unique + extra attributes such as `role`, `created_at`); 1:1 by shared PK or unique FK.
- **Foreign keys always declared** with explicit `ON DELETE` behavior (`RESTRICT` default; `CASCADE` only for true ownership; `SET NULL` when optional).
- **Constraints enforce invariants in the DB:** `NOT NULL` by default, `UNIQUE`, `CHECK` (e.g., `price >= 0`, status in set), exclusion constraints for overlaps. The app is not the only writer.
- **Data types:** `timestamptz` (store UTC), `numeric(12,2)` or integer minor units for money (never float), `text` over arbitrary `varchar(n)`, `boolean`, `jsonb` for genuinely schemaless attributes only, enums via lookup tables or PG enums/check constraints. Store emails lowercase/citext with unique index.
- **Naming:** `snake_case`, plural table names (`users`, `order_items`), singular column names, FK as `<entity>_id`, boolean as `is_/has_`, timestamps as `created_at/updated_at`, index names `idx_<table>_<cols>`, constraints `uq_/fk_/ck_`.
- **Standard columns:** `id`, `created_at`, `updated_at` (trigger or ORM), optional `deleted_at` (soft delete), `created_by`.
- **Soft delete** only when required (recovery/audit): add partial unique indexes (`WHERE deleted_at IS NULL`) and default scopes. Otherwise hard delete + archive/audit table.
- **Audit/history:** append-only audit table or temporal/history tables for regulated or critical entities.
- **Status/state machines:** `status` column with CHECK + transition rules in service layer; keep a `status_history` table if needed.
- **Multi-tenancy:** shared schema with `tenant_id` on every table (+ composite indexes starting with `tenant_id` and Postgres Row-Level Security) is the pragmatic default; schema-per-tenant or DB-per-tenant for strict isolation/large tenants.
- **PII & compliance:** minimize collection, encrypt sensitive columns (or use app-level encryption), plan deletion/export (GDPR), never store raw card data (use a payment provider).
- **Hierarchies:** adjacency list + recursive CTE (simple), `ltree` or closure table for heavy tree queries.

## Indexing basics (design time)
Index every foreign key and every column used in frequent `WHERE`/`JOIN`/`ORDER BY`. Composite index order: equality columns first, then range/sort. Use partial indexes for hot subsets, covering indexes (`INCLUDE`) for index-only scans, GIN for `jsonb`/arrays/full-text, trigram for fuzzy search. Don't over-index (each index slows writes).

## NoSQL (when chosen)
Model around queries, not entities. Embed data read together and bounded in size; reference when unbounded or shared. For DynamoDB define PK/SK and GSIs from access patterns up front. Plan for eventual consistency and idempotent writes.

## Deliverables
ERD (Mermaid), DDL/migration files, data dictionary (table, column, type, constraint, meaning), index plan mapped to key queries, seed/fixture data, retention & backup policy.

## Review checklist
- [ ] Every business rule that can be a constraint is one
- [ ] No repeated groups, no comma-separated lists in a column, no EAV unless justified
- [ ] FKs, indexes, and cascade rules reviewed
- [ ] Money, time zones, and uniqueness handled correctly
- [ ] Scales to expected row counts; hot queries have supporting indexes
