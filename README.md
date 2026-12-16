# Olist Retail Data Platform & Analytical Service (EAS 550)

An end-to-end, reproducible relational data warehouse, dimensional transformation pipeline, and read-only FastAPI analytical service built on the **Olist Brazilian E-Commerce Public Dataset** (CC BY-NC-SA 4.0).

* **Live Production API & Interactive Swagger UI:** <https://olist-retail-data-platform.onrender.com/docs>
* **Live Health Endpoint:** <https://olist-retail-data-platform.onrender.com/health>
* **Team Walkthrough Video (6–8 Minutes):** <https://drive.google.com/file/d/10UUTyVc1DZtd_W6pDEyk6-kruhrT9znP/view?usp=drive_link>

## 1. Project Goal, Data Sources & Terms

### 1.1 Project Goal

The goal of this project is to design, validate, and deploy a production-grade retail analytics platform that transforms raw e-commerce CSV exports into a normalized PostgreSQL operational store (Phase 1), models an audited dimensional star schema in `dbt` (Phase 2), and exposes parameterized, read-only analytical insights over TLS via a hosted FastAPI REST service (Phase 3).

### 1.2 Data Sources & License Terms

* **Dataset:** [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (100k orders placed between 2016 and 2018 across multiple marketplaces in Brazil).
* **License / Terms:** Distributed under the **Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0)** license. All customer and seller identifiers are anonymized cryptographic hashes provided by Olist.
* **Deterministic Subset Policy:** To ensure fast, deterministic local and cloud reproducibility, `src/ingest.py` selects the earliest **10,000** valid orders sorted by `(order_purchase_timestamp ASC, order_id ASC)` along with their **11,192** matching line items, **5,253** products, **890** sellers, **10,000** customer tokens (**9,782** unique buyer accounts), and **6,178** canonical postal prefixes.

## 2. End-to-End System Architecture

```mermaid
flowchart LR
    subgraph Source["Phase 1: Ingestion & 3NF Store"]
        CSV["Raw Olist CSVs<br/>(data/raw/*.csv)"] --> ING["src/ingest.py<br/>(Validation & Upsert)"]
        ING --> PG3NF[("PostgreSQL 3NF<br/>Schema: public<br/>(7 Normalized Tables)")]
    end

    subgraph Transform["Phase 2: dbt Star Schema & Quality"]
        PG3NF --> STG["dbt Staging Views<br/>Schema: analytics_staging<br/>(5 Views)"]
        STG --> MART[("dbt Mart Tables<br/>Schema: analytics_marts<br/>(fct_order_items + 4 Dims)")]
        MART -.-> TESTS["24 Automated dbt Tests<br/>& SQLFluff CI"]
    end

    subgraph Serve["Phase 3: Secure Analytical API"]
        MART --> ROLE["Least-Privilege Role<br/>(olist_reader: SELECT only)"]
        ROLE -->|"TLS (sslmode=require)<br/>Bound SQL Params"| API["FastAPI Service<br/>(Render Free / Uvicorn)"]
        API --> DOCS["Interactive OpenAPI /docs<br/>& JSON REST Endpoints"]
    end
```

### Security & Database Engineering Controls

1. **Least-Privilege Read-Only Role (`sql/readonly_role.sql`):** The FastAPI service connects exclusively as `olist_reader`, which has `USAGE` on `analytics_marts` and `SELECT` privileges strictly on the five star-schema tables (`fct_order_items`, `dim_products`, `dim_sellers`, `dim_customers`, `dim_date`). All access to raw `public.*` and `analytics_staging.*` objects is revoked, and session-level transactions are enforced as `READ ONLY` with a `10s` statement timeout (`app/db.py`).
2. **Credential Separation:** Ingestion (`src/ingest.py`) and `dbt` transformations require administrative/writer credentials (`DB_USER`, `DB_PASSWORD`), whereas the web application uses separate read-only environment variables (`APP_DB_USER`, `APP_DB_PASSWORD`).
3. **Bound Parameters, TLS & Safe Error Handling:** All analytical queries execute via SQLAlchemy `text(...)` with bound `:param` placeholders (preventing SQL injection), connection pooling (`pool_pre_ping=True`), and TLS encryption (`DB_SSLMODE=require` in production). Global exception handlers mask `SQLAlchemyError` (`503`) and unexpected errors (`500`) without exposing credentials, SQL text, or stack traces.

## 3. Repository Structure

```text
olist-retail-data-platform/
├── .github/
│   └── workflows/
│       └── ci.yml                       # GitHub Actions CI: SQLFluff + isolated Postgres + dbt build + pytest
├── .env.example                         # Environment variable template (writer vs. read-only credentials)
├── .gitignore                           # Excludes .env, .venv, dbt target artifacts, and raw CSV files
├── .python-version                      # Pinned Python 3.11 runtime
├── .sqlfluff                            # SQLFluff Postgres dialect configuration
├── docker-compose.yml                   # Local PostgreSQL 16 service with automatic DDL initialization
├── pyproject.toml                       # Project metadata and dependencies managed by uv
├── uv.lock                              # Locked dependency graph for reproducible builds
├── render.yaml                          # Render Free web service blueprint (binds 0.0.0.0:$PORT)
├── README.md                            # Complete project documentation, schemas, findings & runbooks
├── run1_evidence.json                   # Phase 1 verification fingerprint after initial load (Run #1)
├── run2_evidence.json                   # Phase 1 verification fingerprint after idempotent rerun (Run #2)
├── app/
│   ├── __init__.py
│   ├── config.py                        # Pydantic BaseSettings for DB & TLS configuration
│   ├── db.py                            # Pooled SQLAlchemy engine with READ ONLY session enforcement
│   ├── schemas.py                       # Pydantic response models & OpenAPI schema examples
│   └── main.py                          # FastAPI application, 4 GET endpoints, validation & error handlers
├── dbt/
│   ├── dbt_project.yml                  # dbt project configuration (staging=view, marts=table)
│   ├── profiles.yml                     # Environment-driven Postgres profile
│   ├── models/
│   │   ├── staging/                     # _sources.yml + 5 standardized staging views
│   │   └── marts/                       # _marts.yml + fct_order_items + 4 dimension tables
│   └── tests/                           # Singular dbt business-rule & row-count tests
├── docs/
│   ├── contributions.md                 # Team roles, branches/PRs, peer reviews & weekly integration notes
│   ├── phase2_report.md                 # Detailed Phase 2 test logs, query analysis & EXPLAIN note
│   └── screenshots/
│       ├── swagger_overview.png         # Live Render Swagger UI endpoint index & OpenAPI schemas
│       ├── swagger_categories.png       # Live 200 response for monthly category performance
│       ├── swagger_sellers.png          # Live 200 response for top sellers by state
│       └── swagger_pareto.png           # Live 200 response for customer state Pareto spend
├── scripts/
│   ├── generate_ci_fixture.py           # Generates deterministic 50-order CSV fixture for CI
│   ├── test_dbt_failure_demo.sh         # Deliberate invalid fixture test & restoration script
│   └── run_explain_benchmark.py         # 3-run EXPLAIN (ANALYZE, BUFFERS) benchmark script
├── sql/
│   ├── schema.sql                       # Phase 1 PostgreSQL 3NF DDL
│   ├── verify.sql                       # Phase 1 standalone SQL verification suite
│   ├── analytics.sql                    # Phase 2 analytical SQL queries (CTEs + window functions)
│   ├── explain_benchmark.sql            # Phase 2 target query for EXPLAIN plan comparison
│   └── readonly_role.sql                # Phase 3 least-privilege read-only role DDL
├── src/
│   ├── ingest.py                        # Deterministic subsetting, validation, & idempotent upsert
│   └── verify.py                        # Automated verification & rerun fingerprint reporter
└── tests/
    └── test_api.py                      # Automated pytest suite (endpoints, 422 validation, 503 masking, RBAC)
```

## 4. Database Schemas

### 4.1 Phase 1 Source Schema (Normalized 3NF — `public`)

The operational schema resolves the ternary many-to-many relationship among orders, products, and sellers via `order_items(order_id, order_item_id)` and eliminates transitive postal dependencies via `locations(zip_code_prefix)`:

```mermaid
erDiagram
    LOCATIONS ||--o{ CUSTOMERS : "locates (1:N)"
    LOCATIONS ||--o{ SELLERS : "locates (1:N)"
    CUSTOMER_ACCOUNTS ||--|{ CUSTOMERS : "generates per-order token (1:N)"
    CUSTOMERS ||--|| ORDERS : "places (1:1)"
    ORDERS ||--|{ ORDER_ITEMS : "contains (1:N)"
    PRODUCTS ||--o{ ORDER_ITEMS : "sold in (1:N)"
    SELLERS ||--o{ ORDER_ITEMS : "fulfills (1:N)"

    LOCATIONS {
        char(5) zip_code_prefix PK
        varchar(100) city
        char(2) state
    }

    CUSTOMER_ACCOUNTS {
        varchar(32) customer_unique_id PK
    }

    CUSTOMERS {
        varchar(32) customer_id PK
        varchar(32) customer_unique_id FK
        char(5) zip_code_prefix FK
    }

    SELLERS {
        varchar(32) seller_id PK
        char(5) zip_code_prefix FK
    }

    PRODUCTS {
        varchar(32) product_id PK
        varchar(100) product_category_name
        int product_name_length
        int product_description_length
        int product_photos_qty
        int product_weight_g
        int product_length_cm
        int product_height_cm
        int product_width_cm
    }

    ORDERS {
        varchar(32) order_id PK
        varchar(32) customer_id FK "UNIQUE"
        varchar(20) order_status
        timestamp order_purchase_timestamp
        timestamp order_approved_at "NULLABLE"
        timestamp order_delivered_carrier_date "NULLABLE"
        timestamp order_delivered_customer_date "NULLABLE"
        timestamp order_estimated_delivery_date
    }

    ORDER_ITEMS {
        varchar(32) order_id PK, FK
        int order_item_id PK
        varchar(32) product_id FK
        varchar(32) seller_id FK
        timestamp shipping_limit_date
        numeric(10_2) price
        numeric(10_2) freight_value
    }
```

### 4.2 Phase 2 Analytical Star Schema (`analytics_marts`)

The analytical warehouse models line-item facts (`fct_order_items`, 11,192 rows) joined `N:1` to four single-key dimensions (`dim_products`, `dim_sellers`, `dim_customers`, `dim_date`) to prevent fan-out and double-counting:

```mermaid
erDiagram
    DIM_PRODUCTS ||--o{ FCT_ORDER_ITEMS : "categorizes (1:N)"
    DIM_SELLERS ||--o{ FCT_ORDER_ITEMS : "fulfills (1:N)"
    DIM_CUSTOMERS ||--o{ FCT_ORDER_ITEMS : "purchases (1:N)"
    DIM_DATE ||--o{ FCT_ORDER_ITEMS : "dates purchase (1:N)"

    FCT_ORDER_ITEMS {
        varchar(32) order_id PK, FK
        int order_item_id PK
        varchar(32) customer_id FK
        varchar(32) product_id FK
        varchar(32) seller_id FK
        date order_purchase_date FK
        date order_purchase_month
        timestamp order_purchase_timestamp
        varchar(20) order_status
        timestamp shipping_limit_date
        numeric(10_2) item_price
        numeric(10_2) freight_value
        numeric(10_2) total_item_amount
        numeric actual_delivery_days
        boolean is_delivered_on_time
    }

    DIM_PRODUCTS {
        varchar(32) product_id PK
        varchar(100) product_category_name
        int product_name_length
        int product_description_length
        int product_photos_qty
        int product_weight_g
        int product_length_cm
        int product_height_cm
        int product_width_cm
        int product_volume_cm3
    }

    DIM_SELLERS {
        varchar(32) seller_id PK
        char(5) seller_zip_code_prefix
        varchar(100) seller_city
        char(2) seller_state
    }

    DIM_CUSTOMERS {
        varchar(32) customer_id PK
        varchar(32) customer_unique_id
        char(5) customer_zip_code_prefix
        varchar(100) customer_city
        char(2) customer_state
        boolean is_repeat_buyer
    }

    DIM_DATE {
        date date_day PK
        int year_num
        int quarter_num
        int month_num
        varchar(7) year_month
        varchar(15) month_name
        int day_of_week
        boolean is_weekend
    }
```

## 5. Dependencies, Setup, Run & Test Commands

### 5.1 Dependencies (`pyproject.toml` / `uv.lock`)

* **Runtime:** Python `3.11+`, PostgreSQL `16+` (local Docker or hosted Neon PostgreSQL), `uv` package manager
* **Core Libraries:** `fastapi`, `uvicorn[standard]`, `pydantic-settings`, `sqlalchemy`, `psycopg2-binary`, `pandas`, `python-dotenv`, `dbt-postgres`, `sqlfluff`, `pytest`, `httpx`

### 5.2 Complete End-to-End Local Reproduction Runbook

```bash
# 1. Install locked Python environment via uv
uv sync

# 2. Configure local environment variables
cp .env.example .env

# 3. Start local PostgreSQL 16 container (automatically initializes sql/schema.sql)
docker compose up -d

# 4. Phase 1: Ingest 10,000-order deterministic subset & verify idempotency
uv run python src/ingest.py
uv run python src/verify.py > run1_evidence.json
uv run python src/ingest.py
uv run python src/verify.py > run2_evidence.json
diff -u run1_evidence.json run2_evidence.json

# 5. Phase 2: Build dbt staging views, mart tables, and run 24 automated tests
uv run dbt debug --project-dir dbt --profiles-dir dbt
uv run dbt build --project-dir dbt --profiles-dir dbt
uv run sqlfluff lint sql/

# 6. Phase 3: Provision least-privilege read-only role (olist_reader)
docker compose exec -T postgres psql -U postgres -d olist_db < sql/readonly_role.sql

# 7. Run the automated FastAPI & security test suite (6 tests)
uv run pytest -v

# 8. Start the FastAPI analytical service locally (binds 0.0.0.0:8000)
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Once running locally, open **`http://localhost:8000/docs`** to interact with the OpenAPI/Swagger documentation.

## 6. Hosted Deployment, Cold Starts & Contingency Plan

* **Production Web Service:** Deployed on **Render Free** at [**https://olist-retail-data-platform.onrender.com**](https://olist-retail-data-platform.onrender.com) (Swagger UI at **`/docs`**), backed by a managed **Neon PostgreSQL** instance over TLS (`DB_SSLMODE=require`).
* **Cold-Start Behavior:** Render's free tier automatically spins down inactive web services after **15 minutes** without inbound traffic. When waking from an idle state, the first HTTP request experiences a **30–50 second cold start** while the container initializes; subsequent requests execute in **< 200 ms**.
* **Local Reproduction Contingency:** If the hosted free service experiences temporary platform throttling or cold-start delays during evaluation, follow **Section 5.2** above (`docker compose up -d` $\rightarrow$ `ingest.py` $\rightarrow$ `dbt build` $\rightarrow$ `readonly_role.sql` $\rightarrow$ `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000`) to reproduce the exact database state and Swagger UI locally on `http://localhost:8000/docs`.

## 7. Live API Examples & Swagger UI Screenshots

### 7.1 `curl` Request Examples

1. **Health Check (`GET /health`):**

   ```bash
   curl -s "https://olist-retail-data-platform.onrender.com/health"
   ```

   ```json
   {
     "status": "ok",
     "database": "connected"
   }
   ```

2. **Monthly Category Revenue & MoM Growth (`GET /api/v1/categories/monthly-performance`):**

   ```bash
   curl -s "https://olist-retail-data-platform.onrender.com/api/v1/categories/monthly-performance?year_month=2017-05&category=beleza_saude&limit=25"
   ```

   ```json
   {
     "count": 1,
     "message": null,
     "data": [
       {
         "year_month": "2017-05",
         "product_category_name": "beleza_saude",
         "order_count": 149,
         "units_sold": 164,
         "product_revenue_brl": 23418.46,
         "freight_share_pct": 12.55,
         "prev_month_revenue_brl": 22780.85,
         "mom_revenue_growth_pct": 2.8
       }
     ]
   }
   ```

3. **Top Sellers per State by GMV & Delivery SLA (`GET /api/v1/sellers/top-by-state`):**

   ```bash
   curl -s "https://olist-retail-data-platform.onrender.com/api/v1/sellers/top-by-state?state=RJ&min_orders=20&top_n=3"
   ```

   ```json
   {
     "count": 2,
     "message": null,
     "data": [
       {
         "seller_state": "RJ",
         "state_gmv_rank": 1,
         "seller_city": "petropolis",
         "seller_id": "620c87c171fb2a6dd6e8bb4dec959fc6",
         "delivered_orders": 180,
         "total_gmv_brl": 38034.2,
         "avg_delivery_days": 12.5,
         "on_time_delivery_pct": 95.85
       },
       {
         "seller_state": "RJ",
         "state_gmv_rank": 2,
         "seller_city": "rio de janeiro",
         "seller_id": "46dc3b2cc0980fb8ec44634e21d2718e",
         "delivered_orders": 57,
         "total_gmv_brl": 15754.25,
         "avg_delivery_days": 10.76,
         "on_time_delivery_pct": 100.0
       }
     ]
   }
   ```

4. **Customer State Pareto Spend Concentration (`GET /api/v1/customers/state-pareto`):**

   ```bash
   curl -s "https://olist-retail-data-platform.onrender.com/api/v1/customers/state-pareto?min_spend_brl=5000"
   ```

### 7.2 Live Production Swagger UI Screenshots

#### Interactive OpenAPI Documentation (`/docs`)
![Swagger UI Overview](docs/screenshots/swagger_overview.png)

#### Endpoint 1: Monthly Category Revenue & MoM Growth (`200 OK`)
![Swagger Monthly Category Performance](docs/screenshots/swagger_categories.png)

#### Endpoint 2: Top Sellers by State & On-Time Delivery SLA (`200 OK`)
![Swagger Top Sellers by State](docs/screenshots/swagger_sellers.png)

#### Endpoint 3: Customer State Pareto Spend Analysis (`200 OK`)
![Swagger Customer State Pareto](docs/screenshots/swagger_pareto.png)

## 8. Key Analytical Findings & Limitations

### 8.1 Domain Findings

1. **Category Momentum & Shipping Overhead (`/api/v1/categories/monthly-performance`):**
   * In May 2017 (`2017-05`), **`informatica_acessorios`** led all categories in product revenue at **R\$ 27,719.55** across **145 orders** (174 units), surging **+41.79% MoM** over April 2017 (`R$ 19,550.16`), while **`beleza_saude`** ranked second at **R\$ 23,418.46** (**+2.80% MoM**, **12.55%** freight share).
   * High-value compact goods such as `instrumentos_musicais` (**4.20%**) and `relogios_presentes` (**5.95%**) incur far lower shipping-to-price ratios than lower-priced bulky items such as `telefonia` (**28.48%**).

2. **Merchant Concentration & Delivery SLAs (`/api/v1/sellers/top-by-state`):**
   * Top-performing Southeast merchants consistently achieve **95%+ on-time delivery**: in **São Paulo (`SP`)**, the `#1` merchant in Barueri generated **R\$ 49,464.65** GMV across 77 orders (**96.10%** on-time), while in **Rio de Janeiro (`RJ`)**, `#1` in Petrópolis achieved **R\$ 38,034.20** across 180 orders (**95.85%** on-time) and `#2` in Rio de Janeiro city reached **100.00%** on-time delivery across 57 orders.

3. **Regional Pareto Spend Concentration (`/api/v1/customers/state-pareto`):**
   * Across all 27 Brazilian states, **São Paulo (`SP`)** alone accounts for **33.86%** of gross spend (**R\$ 546,773.05** across 3,660 orders). Combined with **Rio de Janeiro (`RJ`, 14.35%)** and **Minas Gerais (`MG`, 11.27%)**, the top three states generate **59.48%** of total revenue, and the top seven states (`SP`, `RJ`, `MG`, `RS`, `PR`, `SC`, `BA`) capture **79.65%** of cumulative spend.

### 8.2 Dataset & Architectural Limitations

* **Temporal Window of the 10,000-Order Subset:** Selecting the earliest 10,000 orders captures Olist's late-2016 through May 2017 ramp-up period rather than full multi-year seasonality (such as November Black Friday spikes).
* **Sparse Sample Sizes in Remote States:** Northern states such as Roraima (`RR`, 0.07% spend share) and Amapá (`AP`, 0.15%) have very small order counts, making state-level averages sensitive to individual orders.
* **Single-Currency & Anonymized Identifiers:** All monetary measures are reported in Brazilian Reais (`BRL`) without inflation adjustment, and Olist's anonymized customer/seller hashes prevent external demographic or merchant-brand enrichment.

## 9. Team Contributions Record

Full branch/PR traceability, peer-review logs, and weekly integration notes are recorded in **[`docs/contributions.md`](docs/contributions.md)**:

| Team Member | GitHub Handle | Primary Role | Key Deliverables Across Phases 1–3 |
| :--- | :--- | :--- | :--- |
| **Ajayi Abiola Ifeoluwa** | `@abiolaif` | Data Architecture, Security & Cloud Delivery Lead | Phase 1 3NF schema (`sql/schema.sql`), Docker Compose setup, deterministic ingestion (`src/ingest.py`); Phase 2 `dbt` star-schema marts (`dbt/models/*`), CI workflow (`.github/workflows/ci.yml`), and Phase 2 report (`docs/phase2_report.md`); Phase 3 least-privilege read-only role (`sql/readonly_role.sql`), TLS pooled connection layer (`app/config.py`, `app/db.py`), Neon + Render Free deployment, and final release freeze (`v1.0-phase3`). |
| **Varshitha Gangadi** | `@Varshareddy016` | Data Quality, Analytical SQL & Test Engineering Lead | Phase 1/2 Python verification & idempotency fingerprinting (`src/verify.py`, `run1_evidence.json`, `run2_evidence.json`); Phase 2 24 automated `dbt` tests (`_marts.yml`, `dbt/tests/*`), CI fixture & deliberate failure demo (`scripts/generate_ci_fixture.py`, `scripts/test_dbt_failure_demo.sh`), analytical SQL & `EXPLAIN (ANALYZE, BUFFERS)` benchmark (`sql/analytics.sql`, `sql/explain_benchmark.sql`, `scripts/run_explain_benchmark.py`); Phase 3 `pytest` API/security suite & Render blueprint (`tests/test_api.py`, `render.yaml`). |
| **Anvesh Sadam** | `@find-me1` | FastAPI Analytical Service & Integration Lead | Phase 3 FastAPI analytical REST endpoints, bound SQL parameters, Pydantic response/validation schemas, and secret-safe error handlers (`app/main.py`, `app/schemas.py`), plus cross-phase SQL verification (`sql/verify.sql`), end-to-end Swagger UI validation, and integration testing across Phases 1–3. |

## 10. AI Usage Disclosure

In accordance with course academic integrity guidelines, the team discloses the following use of AI tools during Phases 1–3:

* **Tools Used:** Google Gemini / LLM coding assistants.
* **Scope of Assistance:** Used as a collaborative engineering assistant to help structure boilerplate for `dbt` model/test YAML configurations, FastAPI Pydantic schemas, SQLFluff formatting rules, and documentation outlines.
* **Human Verification & Ownership:** Every SQL query, schema constraint, `dbt` test, Python module, security permission (`olist_reader`), CI workflow, and live Neon/Render deployment was reviewed, executed, debugged, and verified end-to-end by the team members listed above.