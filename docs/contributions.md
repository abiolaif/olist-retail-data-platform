# Team Contributions & Collaboration Record (EAS 550)

**Repository:** https://github.com/abiolaif/olist-retail-data-platform  
**Live Deployment:** https://olist-retail-data-platform.onrender.com/docs

> **Workflow Note:** Rather than opening separate GitHub Issues, our team scoped deliverables at the start of each phase and tracked all substantive engineering work through dedicated feature branches, Pull Requests (`#1`–`#10`), peer reviews, and automated GitHub Actions CI checks before merging into `main`.

---

## 1. Team Roster & Primary Ownership

| Team Member | GitHub Handle | Primary Technical Ownership |
| :--- | :--- | :--- |
| **Ajayi Abiola Ifeoluwa** | `@abiolaif` | **Data Architecture, Security & Cloud Delivery Lead:** Phase 1 3NF schema (`sql/schema.sql`), Docker Compose setup, deterministic ingestion (`src/ingest.py`), Phase 2 `dbt` star-schema marts (`dbt/models/*`) and Phase 2 report (`docs/phase2_report.md`), GitHub Actions CI (`.github/workflows/ci.yml`), Phase 3 least-privilege PostgreSQL role (`sql/readonly_role.sql`), TLS connection pooling (`app/config.py`, `app/db.py`), Neon + Render Free deployment, and final release freeze (`v1.0-phase3`). |
| **Varshitha Gangadi** | `@Varshareddy016` | **Data Quality, Analytical SQL & Test Engineering Lead:** Phase 1/2 verification & idempotency fingerprinting (`src/verify.py`, `run1_evidence.json`, `run2_evidence.json`), Phase 2 automated `dbt` tests (`_marts.yml`, `dbt/tests/*`), CI fixture & deliberate failure demo (`scripts/generate_ci_fixture.py`, `scripts/test_dbt_failure_demo.sh`), analytical SQL queries & `EXPLAIN (ANALYZE, BUFFERS)` benchmark (`sql/analytics.sql`, `sql/explain_benchmark.sql`, `scripts/run_explain_benchmark.py`), and Phase 3 `pytest` API/security suite & Render blueprint (`tests/test_api.py`, `render.yaml`). |
| **Anvesh Sadam** | `@find-me1` | **FastAPI Analytical Service & Integration Lead:** Phase 3 FastAPI REST endpoints, bound SQL parameters, Pydantic response/validation schemas, and secret-safe error handlers (`app/main.py`, `app/schemas.py`), plus cross-phase SQL review (`sql/verify.sql`), end-to-end Swagger UI validation, and integration testing across Phases 1–3. |

---

## 2. Traceable Artifacts, Branches & Pull Requests

### Phase 1: Relational Modeling & Idempotent Ingestion
* **3NF Schema, Ingestion Pipeline & Design Evidence (`docs/erd-design-and-evidence` — PR #3)**
  * **Owner:** Ajayi Abiola Ifeoluwa (`@abiolaif`) — `sql/schema.sql`, `docker-compose.yml`, `.env.example`, `src/ingest.py`, `pyproject.toml`, `uv.lock`, `README.md`
  * **Peer Reviewers:** Varshitha Gangadi (`@Varshareddy016`) & Anvesh Sadam (`@find-me1`) — verified 3NF decomposition (`locations`), `ON CONFLICT` idempotent upserts, and zero-diff rerun fingerprints (`run1_evidence.json`, `run2_evidence.json` via `src/verify.py` and `sql/verify.sql`)

### Phase 2: Analytical SQL, `dbt` Star Schema & Automated Quality
* **`dbt` Star Schema, Automated Tests & CI (`feat/dbt-star-schema` — PR #4)**
  * **Owners:** Ajayi Abiola Ifeoluwa (`@abiolaif` — `dbt/dbt_project.yml`, `dbt/profiles.yml`, `dbt/models/staging/*`, `dbt/models/marts/*`, `.github/workflows/ci.yml`, `.sqlfluff`) & Varshitha Gangadi (`@Varshareddy016` — `dbt/models/marts/_marts.yml`, `dbt/tests/*`, `scripts/generate_ci_fixture.py`, `scripts/test_dbt_failure_demo.sh`)
  * **Peer Reviewer:** Anvesh Sadam (`@find-me1`) — verified `(order_id, order_item_id)` fact grain, 24 `dbt` tests, and isolated PostgreSQL CI execution
* **Analytical SQL Queries & `EXPLAIN (ANALYZE, BUFFERS)` Benchmark (`feat/analytics-and-explain` — PR #6)**
  * **Owner:** Varshitha Gangadi (`@Varshareddy016`) — `sql/analytics.sql`, `sql/explain_benchmark.sql`, `scripts/run_explain_benchmark.py`
  * **Peer Reviewer:** Ajayi Abiola Ifeoluwa (`@abiolaif`) — verified identical 9-row outputs across baseline/indexed runs and reviewed buffer-hit reductions
* **Phase 2 Technical Report (`docs/phase2-report` — PR #7)**
  * **Owner:** Ajayi Abiola Ifeoluwa (`@abiolaif`) — `docs/phase2_report.md`
  * **Peer Reviewers:** Varshitha Gangadi (`@Varshareddy016`) & Anvesh Sadam (`@find-me1`) — reviewed star-schema Mermaid ERD, deliberate `dbt` failure logs, and `EXPLAIN` plan analysis

### Phase 3: Analytical Application, Least-Privilege Security & Hosted Delivery
* **Least-Privilege Read-Only Role & TLS DB Pool (`feat/readonly-role-and-db` — PR #8)**
  * **Owner:** Ajayi Abiola Ifeoluwa (`@abiolaif`) — `sql/readonly_role.sql`, `app/config.py`, `app/db.py`, `.github/workflows/ci.yml`
  * **Peer Reviewers:** Anvesh Sadam (`@find-me1`) & Varshitha Gangadi (`@Varshareddy016`) — verified `olist_reader` denies `public.*` access and enforces read-only transactions
* **FastAPI Analytical Endpoints & Pydantic Schemas (`feat/fastapi-core-endpoints` — PR #9)**
  * **Owner:** Anvesh Sadam (`@find-me1`) — `app/schemas.py`, `app/main.py`
  * **Peer Reviewer:** Ajayi Abiola Ifeoluwa (`@abiolaif`) — verified OpenAPI `/docs` generation, bound `:param` SQL queries, and `503`/`500` secret masking
* **Automated `pytest` API/Security Suite & Render Blueprint (`feat/api-tests-and-render-config` — PR #10)**
  * **Owner:** Varshitha Gangadi (`@Varshareddy016`) — `tests/test_api.py`, `render.yaml`
  * **Peer Reviewers:** Ajayi Abiola Ifeoluwa (`@abiolaif`) & Anvesh Sadam (`@find-me1`) — verified all 6 `pytest` tests in CI and live Render deployment (`docs/screenshots/*`, `README.md`, tag `v1.0-phase3`)

---

## 3. Weekly Integration Notes

* **Phase 1 Integration (Schema & Ingestion):** Agreed on a deterministic 10,000-order subset (`11,192` line items) sorted by `(order_purchase_timestamp, order_id)` and decomposed `locations` (`zip_code_prefix` -> `city, state`) to eliminate transitive dependencies while keeping ingestion under 15 seconds. Resolved timestamp clock-skew edge cases by logging anomalies in `src/verify.py` rather than dropping valid delivered orders.
* **Phase 2 Integration (`dbt` Marts, CI & Query Tuning):** Standardized `analytics_staging` (views) and `analytics_marts` (tables) schemas in `dbt`, added SQLFluff linting (`postgres` dialect) for `sql/*.sql`, and isolated GitHub Actions CI on a dedicated `postgres:16-alpine` container using a 50-order deterministic fixture. Integrated `EXPLAIN (ANALYZE, BUFFERS)` findings showing composite indexes cut `dim_products` buffer reads by 91.8%.
* **Phase 3 Integration (Security, FastAPI & Render Free):** Separated ingestion/`dbt` writer credentials (`DB_USER`) from application read-only credentials (`APP_DB_USER=olist_reader`), configured TLS (`DB_SSLMODE=require`) between Render Free and Neon PostgreSQL, set Render's health check path to `/health`, and verified all endpoints via automated `pytest` tests and live Swagger UI captures.