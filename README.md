# Olist Commerce Analytics Pipeline (EAS 550)

An end-to-end, reproducible relational data warehouse and analytics pipeline built on the **Olist Brazilian E-Commerce Public Dataset** (CC BY-NC-SA 4.0).

This repository implements:
* **Phase 1 — Relational Modeling & Idempotent Ingestion:** A normalized 3NF PostgreSQL foundation (`public` schema), deterministic dataset subsetting, transactional `ON CONFLICT` upserts via `uv`, and automated verification checks.
* **Phase 2 — Analytical SQL, `dbt` Star Schema & Automated Quality:** A dimensional star schema (`analytics_staging` views and `analytics_marts` tables), 24 automated `dbt` tests, SQLFluff + GitHub Actions CI on an isolated Postgres service, three analytical queries, and an `EXPLAIN (ANALYZE, BUFFERS)` performance comparison (see [`docs/phase2_report.md`](docs/phase2_report.md)).

## 1. Repository Structure

```text
olist-retail-data-platform/
├── .github/
│   └── workflows/
│       └── ci.yml                       # GitHub Actions CI: SQLFluff + isolated Postgres + dbt build
├── .env.example                         # Environment variable template (credentials excluded from Git)
├── .gitignore                           # Excludes .env, .venv, dbt artifacts, and raw CSV data files
├── .python-version                      # Pinned Python 3.11 runtime
├── .sqlfluff                            # SQLFluff Postgres dialect configuration
├── docker-compose.yml                   # PostgreSQL 16 service with automatic DDL initialization
├── pyproject.toml                       # Project metadata and dependencies managed by uv
├── uv.lock                              # Locked dependency graph for reproducible builds
├── README.md                            # Setup runbook, ERD, 3NF Design Note, and Phase 1/2 overview
├── run1_evidence.json                   # Phase 1 verification fingerprint after initial load (Run #1)
├── run2_evidence.json                   # Phase 1 verification fingerprint after idempotent rerun (Run #2)
├── dbt/
│   ├── dbt_project.yml                  # dbt project configuration (staging=view, marts=table)
│   ├── profiles.yml                     # Environment-driven Postgres profile
│   ├── models/
│   │   ├── staging/                     # _sources.yml + 5 standardized staging views
│   │   └── marts/                       # _marts.yml + fct_order_items + 4 dimension tables
│   └── tests/                           # Singular dbt business-rule & row-count tests
├── docs/
│   └── phase2_report.md                 # Star-schema diagram, test failure log, query analysis & EXPLAIN note
├── scripts/
│   ├── generate_ci_fixture.py           # Generates deterministic 50-order CSV fixture for CI
│   ├── test_dbt_failure_demo.sh         # Deliberate invalid fixture test & restoration script
│   └── run_explain_benchmark.py         # 3-run EXPLAIN (ANALYZE, BUFFERS) benchmark script
├── sql/
│   ├── schema.sql                       # Phase 1 PostgreSQL 3NF DDL
│   ├── verify.sql                       # Phase 1 standalone SQL verification suite
│   ├── analytics.sql                    # Phase 2 analytical SQL queries (CTEs + window functions)
│   └── explain_benchmark.sql            # Phase 2 target query for EXPLAIN plan comparison
└── src/
    ├── ingest.py                        # Deterministic subsetting, validation, & idempotent upsert
    └── verify.py                        # Automated verification & rerun fingerprint reporter
```

## 2. Setup & Execution Runbook (`uv` + Docker)

### Prerequisites

* **Docker & Docker Compose** (or local **PostgreSQL 14+**)
* **Python 3.11+** and [**`uv`**](https://docs.astral.sh/uv/)
* Raw Olist CSV files placed in `./data/raw/`:
  * `olist_orders_dataset.csv`
  * `olist_customers_dataset.csv`
  * `olist_order_items_dataset.csv`
  * `olist_products_dataset.csv`
  * `olist_sellers_dataset.csv`

### Phase 1 Commands: 3NF Ingestion & Idempotency Verification

```bash
# 1. Install locked Python environment via uv
uv sync

# 2. Configure local database credentials
cp .env.example .env

# 3. Start an empty PostgreSQL 16 container (automatically executes sql/schema.sql on init)
docker compose up -d

# 4. Run initial ingestion (Run #1) and capture verification baseline
uv run python src/ingest.py
uv run python src/verify.py > run1_evidence.json

# 5. Re-run ingestion (Run #2) to prove idempotency and verify identical database state
uv run python src/ingest.py
uv run python src/verify.py > run2_evidence.json

# 6. Confirm zero logical data change across reruns (must return empty diff)
diff -u run1_evidence.json run2_evidence.json
```

### Phase 2 Commands: `dbt` Build, Quality Tests, Analytical SQL & `EXPLAIN` Benchmark

```bash
# 1. Validate dbt profile and build all staging views, mart tables, and 24 data tests
uv run dbt debug --project-dir dbt --profiles-dir dbt
uv run dbt build --project-dir dbt --profiles-dir dbt

# 2. Generate dbt documentation catalog and manifest
uv run dbt docs generate --project-dir dbt --profiles-dir dbt

# 3. Lint plain SQL scripts in sql/ with SQLFluff
uv run sqlfluff lint sql/

# 4. Demonstrate deliberate dbt test failure & recovery on valid data
bash scripts/test_dbt_failure_demo.sh

# 5. Execute the three analytical SQL queries
docker compose exec -T postgres psql -U postgres -d olist_db < sql/analytics.sql

# 6. Run the 3x EXPLAIN (ANALYZE, BUFFERS) baseline vs. indexed benchmark
uv run python scripts/run_explain_benchmark.py
```

## 3. Phase 1 Entity-Relationship Diagram (3NF Source Schema)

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

## 4. Relational Design Note (3NF)

### 4.1 Domain Entities & Many-to-Many Resolution

The core operational grain of the Olist retail domain is the **order line item** (`order_items`), uniquely identified by `(order_id, order_item_id)`. Because a single customer order can include multiple products fulfilled by multiple independent merchants (`sellers`), `order_items` resolves the ternary many-to-many relationship among `orders`, `products`, and `sellers` across seven normalized relations:

1. **`locations`**: Canonical Brazilian 5-digit postal prefixes (`zip_code_prefix`) mapped to city and 2-letter state codes.
2. **`customer_accounts`**: Persistent human buyer identities (`customer_unique_id`) enabling repeat-purchase analysis.
3. **`customers`**: Order-specific customer tokens (`customer_id`) linking each order to a `customer_unique_id` and `zip_code_prefix`.
4. **`sellers`**: Merchants fulfilling line items, linked to `locations`.
5. **`products`**: Catalog items with category labels and physical package attributes.
6. **`orders`**: Order header records (`1:1` with `customers` via `UNIQUE` foreign key on `customer_id`).
7. **`order_items`**: Associative line items resolving the many-to-many relationships between `orders`, `products`, and `sellers`.

### 4.2 Functional Dependencies (FDs)

* **`locations`**: `zip_code_prefix` → `{city, state}`
* **`customer_accounts`**: `customer_unique_id` → `∅` *(entity key)*
* **`customers`**: `customer_id` → `{customer_unique_id, zip_code_prefix}`
* **`sellers`**: `seller_id` → `zip_code_prefix`
* **`products`**: `product_id` → `{product_category_name, product_name_length, product_description_length, product_photos_qty, product_weight_g, product_length_cm, product_height_cm, product_width_cm}`
* **`orders`**: `order_id` → `{customer_id, order_status, order_purchase_timestamp, order_approved_at, order_delivered_carrier_date, order_delivered_customer_date, order_estimated_delivery_date}` *(with `customer_id` also a candidate key via `UNIQUE`)*
* **`order_items`**: `{order_id, order_item_id}` → `{product_id, seller_id, shipping_limit_date, price, freight_value}`

### 4.3 Proof of Third Normal Form (3NF)

1. **First Normal Form (1NF)**: Every attribute across all seven tables holds an atomic scalar value, repeating item groups are separated into `order_items`, and every table defines an explicit primary key.
2. **Second Normal Form (2NF)**: Six tables have single-column primary keys and are automatically in 2NF. In `order_items(order_id, order_item_id)`, every non-prime attribute depends on the **entire** composite key (`order_item_id` `1..N` has no meaning without `order_id`), so no partial dependencies exist.
3. **Third Normal Form (3NF)**: Decomposing `locations` eliminates the transitive dependency `customer_id` → `zip_code_prefix` → `{city, state}` (and identically for `sellers`), preventing update anomalies across shared postal prefixes.

### 4.4 Valid Domain Exceptions & Constraint Design

* **Nullable Post-Purchase Timestamps (`orders`)**: `order_approved_at`, `order_delivered_carrier_date`, and `order_delivered_customer_date` allow `NULL` for unshipped or canceled orders.
* **Timestamp Sequence Tolerance**: Minor carrier clock skew is tolerated in DDL and surfaced by `src/verify.py` under `temporal_anomalies`.
* **Non-Negative Financial Measures (`price >= 0`, `freight_value >= 0`)**: Permits legitimate promotional items and free-shipping campaigns (`0.00`).
* **Missing Product Metadata**: Missing `product_category_name` values are imputed as `'uncategorized'` (`NOT NULL`), while physical dimensions allow `NULL` (`>= 0` when present).

## 5. Phase 1 Verification & Rerun Evidence

| Table / Check | Count / Value | Notes |
| :--- | :---: | :--- |
| `locations` | **6,178** | Deduplicated 5-digit postal prefixes across subset customers & sellers |
| `customer_accounts` | **9,782** | Distinct `customer_unique_id` buyers across 10,000 orders |
| `customers` | **10,000** | Order-level customer tokens (`1:1` with `orders`) |
| `sellers` | **890** | Distinct merchants fulfilling items in the 10,000-order subset |
| `products` | **5,253** | Distinct products sold in the subset |
| `orders` | **10,000** | Earliest 10,000 valid orders sorted by `(order_purchase_timestamp, order_id)` |
| `order_items` | **11,192** | Line items matching the 10,000-order subset (`SUM(price) = 1420857.13`, `SUM(freight_value) = 216858.65`) |
| Duplicate / Orphan / Negative Violations | **0** | Verified identically across `run1_evidence.json` and `run2_evidence.json` (`diff -u` exit code `0`) |

## 6. Phase 2 Summary: Analytical Star Schema, Quality CI & Performance

Full details, the Mermaid star-schema diagram, `dbt` deliberate failure logs, analytical query interpretations, and `EXPLAIN (ANALYZE, BUFFERS)` execution plans are documented in **[`docs/phase2_report.md`](docs/phase2_report.md)**:

* **Star Schema (`analytics_marts`):** `fct_order_items` (`11,192` line-item rows) joined `N:1` to `dim_products` (`5,253`), `dim_sellers` (`890`), `dim_customers` (`10,000`), and `dim_date` (`256`).
* **Automated Quality & CI:** 24 `dbt` tests (`unique`, `not_null`, `relationships`, `accepted_values`, `assert_non_negative_amounts`, and `assert_expected_fact_row_count`) plus SQLFluff linting run automatically on every push and PR to `main` against an isolated PostgreSQL 16 service in GitHub Actions.
* **Query Plan Comparison:** Adding composite covering indexes reduced `dim_products` buffer reads from **73 pages to 6 pages** (`Index Only Scan`, `Heap Fetches: 0`) and lowered average execution time across 3 runs from **`1.933 ms` to `1.800 ms`** (`-15.6%` total buffer hits) while producing identical results.