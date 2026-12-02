# Phase 2 Report: Analytical SQL, Automated Quality & Query Performance (EAS 550)

This report documents the Phase 2 analytical transformation layer built on top of the normalized 3NF Olist PostgreSQL warehouse (`public` schema), covering star-schema dimensional modeling in `dbt`, automated data quality testing and CI, three analytical SQL queries, and an `EXPLAIN (ANALYZE, BUFFERS)` execution-plan investigation.

---

## 1. Star-Schema Dimensional Model

### 1.1 Dimensional Architecture Diagram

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

### 1.2 Fact Grain, Measures & Fan-Out Prevention

* **Staging Layer (`analytics_staging` — materialized as views):**
  * `stg_orders`: Standardizes `order_status`, derives `order_purchase_date` and `order_purchase_month`, computes `actual_delivery_days` (guarded against minor carrier clock skew where delivery precedes purchase), and evaluates `is_delivered_on_time`.
  * `stg_order_items`: Casts monetary columns (`item_price`, `freight_value`) and computes `total_item_amount = item_price + freight_value`.
  * `stg_products`: Imputes missing categories as `'uncategorized'` and derives `product_volume_cm3`.
  * `stg_sellers` & `stg_customers`: Denormalize canonical `city` and `state` attributes from `public.locations` onto seller and customer entities.
* **Fact Grain (`analytics_marts.fct_order_items` — 11,192 rows):**
  * Each row represents **one order line item** uniquely identified by `(order_id, order_item_id)`.
* **Additive vs. Order-Level Measures:**
  * **Additive line-item measures:** `item_price`, `freight_value`, and `total_item_amount` can be summed safely across any dimension slice (`product_category_name`, `seller_state`, `customer_state`, or `year_month`).
  * **Order-level attributes:** `actual_delivery_days` and `is_delivered_on_time` originate at the order header level (`10,000` distinct orders). Order counts are always aggregated via `COUNT(DISTINCT order_id)` rather than `COUNT(*)`.
* **Preventing Fan-Out and Double-Counting:**
  * Every dimension table (`dim_products` [5,253 rows], `dim_sellers` [890 rows], `dim_customers` [10,000 rows], and `dim_date` [256 rows]) enforces a strict single-column primary key (`unique` + `not_null`). Joining any combination of dimensions to `fct_order_items` (`N:1` relationships) preserves the exact `11,192` line-item row count with zero row multiplication.

---

## 2. Automated `dbt` Data Tests, Documentation & Deliberate Failure Evidence

### 2.1 Test Coverage & Documentation (`dbt docs generate`)

All models and key columns are documented in `dbt/models/marts/_marts.yml` and `dbt/models/staging/_sources.yml`, and `uv run dbt docs generate --project-dir dbt --profiles-dir dbt` compiles `manifest.json` and `catalog.json` cleanly. Twenty-four automated `dbt` data tests execute during `dbt build`:

1. **Key Uniqueness & Non-Nullness (`unique`, `not_null`):** Enforced on primary keys `dim_products.product_id`, `dim_sellers.seller_id`, `dim_customers.customer_id`, `dim_date.date_day`, and all foreign keys and monetary columns in `fct_order_items`.
2. **Referential Integrity (`relationships`):** Verifies zero orphaned keys between `fct_order_items` and `dim_products`, `dim_sellers`, `dim_customers`, and `dim_date`.
3. **Domain Enum Validation (`accepted_values`):** Restricts `fct_order_items.order_status` to Olist's 8 valid lifecycle states (`created`, `approved`, `invoiced`, `processing`, `shipped`, `delivered`, `unavailable`, `canceled`).
4. **Custom Business Rule (`dbt/tests/assert_non_negative_amounts.sql`):** Fails if `item_price < 0`, `freight_value < 0`, or `total_item_amount <> item_price + freight_value`.
5. **Expected Nonzero Fact Row Count (`dbt/tests/assert_expected_fact_row_count.sql`):** Fails if `fct_order_items` has `0` rows or if the 10,000-order subset deviates from `11,192` line items.

### 2.2 Deliberate Invalid Fixture Failure & Recovery Log

Running `bash scripts/test_dbt_failure_demo.sh` confirms that `dbt build` passes on valid data (`PASS=34, ERROR=0`), catches a deliberately injected invalid row (`order_status = 'corrupted_status'`), and recovers completely once the invalid fixture is removed:

```text
=== 1. Baseline: verify dbt build passes on valid data ===
00:21:09  Found 10 models, 24 data tests, 7 sources, 478 macros
00:21:10  Finished running 5 table models, 24 data tests, 5 view models in 0 hours 0 minutes and 0.59 seconds (0.59s).
00:21:10  Done. PASS=34 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=34

=== 2. Insert deliberate invalid row (unknown order_status='corrupted_status') ===
ALTER TABLE
INSERT 0 1
INSERT 0 1
INSERT 0 1
INSERT 0 1

=== 3. Run dbt build (expecting accepted_values test failure) ===
00:21:12  9 of 34 OK created sql table model analytics_marts.fct_order_items ............. [SELECT 11193 in 0.07s]
00:21:12  20 of 34 FAIL 1 accepted_values_fct_order_items_order_status__created__approved__invoiced__processing__shipped__delivered__unavailable__canceled  [FAIL 1 in 0.04s]
00:21:12  Completed with 1 error, 0 partial successes, and 0 warnings:
00:21:12  [ERROR]: in test accepted_values_fct_order_items_order_status__created__approved__invoiced__processing__shipped__delivered__unavailable__canceled (models/marts/_marts.yml)
00:21:12    Got 1 result, configured to fail if != 0
00:21:12  Done. PASS=33 WARN=0 ERROR=1 SKIP=0 NO-OP=0 REUSED=0 TOTAL=34
SUCCESS: dbt caught the deliberate invalid row as expected.

=== 4. Clean up invalid fixture and restore DDL constraint ===
DELETE 1
DELETE 1
DELETE 1
ALTER TABLE

=== 5. Re-run dbt build to confirm full recovery ===
00:21:14  9 of 34 OK created sql table model analytics_marts.fct_order_items ............. [SELECT 11192 in 0.07s]
00:21:14  Finished running 5 table models, 24 data tests, 5 view models in 0 hours 0 minutes and 0.56 seconds (0.56s).
00:21:14  Done. PASS=34 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=34
```

### 2.3 Continuous Integration (GitHub Actions)

The workflow `.github/workflows/ci.yml` triggers on every `push` and `pull_request` targeting `main`:
1. Lints all plain SQL scripts in `sql/` via `uv run sqlfluff lint sql/`.
2. Spins up an isolated `postgres:16-alpine` service container (`olist_ci_db`) so CI never touches the local database.
3. Initializes `sql/schema.sql`, generates a deterministic 50-order CSV fixture (`scripts/generate_ci_fixture.py`), ingests and verifies it via `src/ingest.py` and `src/verify.py`, and executes `uv run dbt debug` and `uv run dbt build`.

---

## 3. Analytical SQL Queries & Business Interpretation (`sql/analytics.sql`)

### Query 1: Monthly Category Revenue, Freight Share & Month-over-Month Growth
* **SQL Constructs:** Multi-table inner joins (`fct_order_items`, `dim_products`, `dim_date`), distinct order aggregation, CTE (`monthly_category_sales`), and `LAG()` window function partitioned by `product_category_name`.
* **Key Measures & Findings:**
  * In `2017-05` (the latest full month in the 10,000-order subset), **`informatica_acessorios`** led all categories with **R$ 27,719.55** in product revenue across **145 orders** (174 units), representing a **+41.79% MoM increase** over April 2017 (`R$ 19,550.16`).
  * **`beleza_saude`** ranked second in `2017-05` at **R$ 23,418.46** (+2.80% MoM), whereas **`cama_mesa_banho`** (highest order count at 162 orders, R$ 15,780.85) declined **-35.19% MoM** from April (`R$ 24,347.69`).
  * **Freight Share Insights:** High-value compact goods such as `instrumentos_musicais` (**4.20%**) and `relogios_presentes` (**5.95%**) exhibit low shipping-to-price ratios, while lower-priced bulky items such as `telefonia` (**28.48%**) and `utilidades_domesticas` (**22.15%**) carry substantial shipping overhead relative to item price.

### Query 2: Top-3 Sellers per State by GMV & On-Time Delivery Rate
* **SQL Constructs:** Star-schema join (`fct_order_items` $\bowtie$ `dim_sellers`), conditional aggregation (`COUNT(*) FILTER (WHERE ...)`), CTEs (`seller_performance`, `ranked_sellers`), and `RANK() OVER (PARTITION BY seller_state ORDER BY total_gmv_brl DESC)`.
* **Key Measures & Findings:**
  * Among merchants with at least 5 delivered orders in the subset (34 top-3 state entries across 14 states), **São Paulo (`SP`)** dominates merchant volume: `#1` in **Barueri** (`7e93a43ef30c4f03f38b393420bc753a`) generated **R$ 49,464.65** across 77 orders (96.10% on-time, 14.19 avg days), followed by `#2` in **São Paulo** (`7a67c85e85bb2ce8582c35f2203ad736`) with **199 delivered orders** (R$ 23,969.99, 11.20 avg days).
  * **Rio de Janeiro (`RJ`)** `#1` in **Petrópolis** (`620c87c171fb2a6dd6e8bb4dec959fc6`) achieved **R$ 38,034.20** across 180 orders with a **95.85%** on-time delivery rate, while `#2` in Rio de Janeiro city (`46dc3b2cc0980fb8ec44634e21d2718e`) maintained **100.00% on-time delivery** across 57 orders (10.76 avg days).

### Query 3: Customer State Pareto Analysis (Cumulative Spend Share & Repeat Buyer Mix)
* **SQL Constructs:** Star-schema join (`fct_order_items` $\bowtie$ `dim_customers`), conditional repeat-buyer filtering, CTE (`state_summary`), and cumulative `SUM(gross_spend_brl) OVER (ORDER BY gross_spend_brl DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)`.
* **Key Measures & Findings:**
  * Across all **27 Brazilian states**, demand is heavily concentrated in the Southeast and South: **São Paulo (`SP`)** alone accounts for **33.86%** of gross spend (**R$ 546,773.05** across 3,660 orders and 3,584 unique buyers).
  * Together, the top three states—**`SP` (33.86%)**, **`RJ` (14.35%)**, and **`MG` (11.27%)**—generate **59.48%** of total revenue, and the top seven states (`SP`, `RJ`, `MG`, `RS`, `PR`, `SC`, `BA`) account for **79.65%** of cumulative spend (classic 80/20 Pareto concentration).
  * Repeat-buyer orders (`is_repeat_buyer = TRUE`) are concentrated in core metropolitan markets (`154` in `SP`, `62` in `RJ`, `52` in `MG`), whereas remote northern states (`RR` at 0.07% share, `AP` at 0.15%) exhibit minimal order volume.

---

## 4. Query Execution Plan & Performance Note (`EXPLAIN (ANALYZE, BUFFERS)`)

### 4.1 Benchmark Setup & Target Query

We evaluated `sql/explain_benchmark.sql`, which joins `fct_order_items`, `dim_products`, and `dim_sellers` to compute Q1 2017 (`2017-01-01` to `2017-03-31`) delivered order counts, item counts, total revenue, and average delivery duration by seller state for the `beleza_saude` category:

```sql
SELECT
    p.product_category_name,
    s.seller_state,
    COUNT(DISTINCT f.order_id) AS orders_cnt,
    COUNT(*) AS items_cnt,
    ROUND(SUM(f.item_price), 2) AS total_price,
    ROUND(AVG(f.actual_delivery_days), 2) AS avg_delivery_days
FROM analytics_marts.fct_order_items AS f
INNER JOIN analytics_marts.dim_products AS p
    ON f.product_id = p.product_id
INNER JOIN analytics_marts.dim_sellers AS s
    ON f.seller_id = s.seller_id
WHERE f.order_status = 'delivered'
  AND f.order_purchase_date BETWEEN DATE '2017-01-01' AND DATE '2017-03-31'
  AND p.product_category_name = 'beleza_saude'
GROUP BY p.product_category_name, s.seller_state
ORDER BY total_price DESC;
```

* **Relation Sizes Analyzed (`ANALYZE` run prior to each phase):**
  * `analytics_marts.fct_order_items`: **11,192 rows** (340 8-kB heap pages $\approx$ 2.72 MB)
  * `analytics_marts.dim_products`: **5,253 rows** (73 8-kB heap pages $\approx$ 584 kB)
  * `analytics_marts.dim_sellers`: **890 rows** (16 8-kB heap pages $\approx$ 128 kB)
* **Comparison Strategy (`scripts/run_explain_benchmark.py`):**
  * **Version 1 (Baseline):** No secondary indexes on `analytics_marts` tables.
  * **Version 2 (Composite Covering Indexes):** Added `idx_dim_products_category ON dim_products (product_category_name, product_id)` and `idx_fct_items_status_date_prod ON fct_order_items (order_status, order_purchase_date, product_id) INCLUDE (seller_id, order_id, item_price, actual_delivery_days)`, followed by `ANALYZE`. Both versions returned the exact same **9 result rows**.

### 4.2 Execution Time Summary (3 Runs per Version)

| Run # | Version 1: Baseline (ms) | Version 2: Indexed (ms) | Buffer Hits (V1 $\rightarrow$ V2) | Returned Rows |
| :--- | :---: | :---: | :---: | :---: |
| **Run 1** | `2.012 ms` | `1.865 ms` | `429` $\rightarrow$ `362` pages | `9` (identical) |
| **Run 2** | `1.889 ms` | `1.793 ms` | `429` $\rightarrow$ `362` pages | `9` (identical) |
| **Run 3** | `1.898 ms` | `1.741 ms` | `429` $\rightarrow$ `362` pages | `9` (identical) |
| **Average** | **`1.933 ms`** | **`1.800 ms`** | **$-67$ buffer hits ($-15.6\%$)** | **`9` (verified)** |

### 4.3 Full Execution Plans (`EXPLAIN (ANALYZE, BUFFERS)` — Run 3)

#### Version 1 Plan (Baseline — No Mart Indexes)
```text
Sort  (cost=765.42..765.46 rows=19 width=98) (actual time=1.856..1.857 rows=9 loops=1)
  Sort Key: (round(sum(f.item_price), 2)) DESC
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=429
  ->  GroupAggregate  (cost=759.31..765.01 rows=19 width=98) (actual time=1.784..1.852 rows=9 loops=1)
        Group Key: s.seller_state
        Buffers: shared hit=429
        ->  Sort  (cost=759.31..760.19 rows=355 width=63) (actual time=1.780..1.790 rows=444 loops=1)
              Sort Key: s.seller_state, f.order_id
              Sort Method: quicksort  Memory: 63kB
              Buffers: shared hit=429
              ->  Hash Join  (cost=178.83..744.27 rows=355 width=63) (actual time=0.336..1.530 rows=444 loops=1)
                    Hash Cond: ((f.seller_id)::text = (s.seller_id)::text)
                    Buffers: shared hit=429
                    ->  Hash Join  (cost=142.80..703.36 rows=355 width=93) (actual time=0.221..1.354 rows=444 loops=1)
                          Hash Cond: ((f.product_id)::text = (p.product_id)::text)
                          Buffers: shared hit=413
                          ->  Seq Scan on fct_order_items f  (cost=0.00..535.86 rows=5641 width=111) (actual time=0.001..0.788 rows=5668 loops=1)
                                Filter: ((order_purchase_date >= '2017-01-01'::date) AND (order_purchase_date <= '2017-03-31'::date) AND (order_status = 'delivered'::text))
                                Rows Removed by Filter: 5524
                                Buffers: shared hit=340
                          ->  Hash  (cost=138.66..138.66 rows=331 width=48) (actual time=0.213..0.213 rows=331 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 34kB
                                Buffers: shared hit=73
                                ->  Seq Scan on dim_products p  (cost=0.00..138.66 rows=331 width=48) (actual time=0.001..0.185 rows=331 loops=1)
                                      Filter: (product_category_name = 'beleza_saude'::text)
                                      Rows Removed by Filter: 4922
                                      Buffers: shared hit=73
                    ->  Hash  (cost=24.90..24.90 rows=890 width=36) (actual time=0.112..0.112 rows=890 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 68kB
                          Buffers: shared hit=16
                          ->  Seq Scan on dim_sellers s  (cost=0.00..24.90 rows=890 width=36) (actual time=0.002..0.046 rows=890 loops=1)
                                Buffers: shared hit=16
Planning Time: 0.102 ms
Execution Time: 1.898 ms
```

#### Version 2 Plan (With Composite Covering Indexes)
```text
Sort  (cost=648.83..648.88 rows=19 width=98) (actual time=1.702..1.703 rows=9 loops=1)
  Sort Key: (round(sum(f.item_price), 2)) DESC
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=362
  ->  GroupAggregate  (cost=642.72..648.42 rows=19 width=98) (actual time=1.631..1.698 rows=9 loops=1)
        Group Key: s.seller_state
        Buffers: shared hit=362
        ->  Sort  (cost=642.72..643.61 rows=355 width=63) (actual time=1.628..1.638 rows=444 loops=1)
              Sort Key: s.seller_state, f.order_id
              Sort Method: quicksort  Memory: 63kB
              Buffers: shared hit=362
              ->  Hash Join  (cost=62.24..627.68 rows=355 width=63) (actual time=0.173..1.373 rows=444 loops=1)
                    Hash Cond: ((f.seller_id)::text = (s.seller_id)::text)
                    Buffers: shared hit=362
                    ->  Hash Join  (cost=26.21..586.78 rows=355 width=93) (actual time=0.058..1.199 rows=444 loops=1)
                          Hash Cond: ((f.product_id)::text = (p.product_id)::text)
                          Buffers: shared hit=346
                          ->  Seq Scan on fct_order_items f  (cost=0.00..535.86 rows=5641 width=111) (actual time=0.001..0.791 rows=5668 loops=1)
                                Filter: ((order_purchase_date >= '2017-01-01'::date) AND (order_purchase_date <= '2017-03-31'::date) AND (order_status = 'delivered'::text))
                                Rows Removed by Filter: 5524
                                Buffers: shared hit=340
                          ->  Hash  (cost=22.07..22.07 rows=331 width=48) (actual time=0.053..0.053 rows=331 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 34kB
                                Buffers: shared hit=6
                                ->  Index Only Scan using idx_dim_products_category on dim_products p  (cost=0.28..22.07 rows=331 width=48) (actual time=0.009..0.028 rows=331 loops=1)
                                      Index Cond: (product_category_name = 'beleza_saude'::text)
                                      Heap Fetches: 0
                                      Buffers: shared hit=6
                    ->  Hash  (cost=24.90..24.90 rows=890 width=36) (actual time=0.111..0.111 rows=890 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 68kB
                          Buffers: shared hit=16
                          ->  Seq Scan on dim_sellers s  (cost=0.00..24.90 rows=890 width=36) (actual time=0.002..0.046 rows=890 loops=1)
                                Buffers: shared hit=16
Planning Time: 0.105 ms
Execution Time: 1.741 ms
```

### 4.4 Plan Interpretation, Caching & Small-Data Limitations

1. **Scan and Join Operators:**
   * In **Version 1**, PostgreSQL performs full sequential scans across all three tables (`Seq Scan` on `fct_order_items` [340 pages], `dim_products` [73 pages], and `dim_sellers` [16 pages]), builds two compact in-memory hash tables (`34 kB` for `dim_products` and `68 kB` for `dim_sellers`, each fitting in `1 batch`), executes two `Hash Join` stages, sorts the 444 matched rows on `(s.seller_state, f.order_id)` to compute `COUNT(DISTINCT f.order_id)`, and aggregates via `GroupAggregate`.
   * In **Version 2**, the planner replaces the `Seq Scan` on `dim_products` (which previously discarded 4,922 of 5,253 rows) with an **`Index Only Scan` on `idx_dim_products_category`** (`Heap Fetches: 0`), cutting `dim_products` buffer reads from **73 pages down to 6 pages** (`-91.8%` I/O on that table) and dropping that sub-plan's cost from `138.66` to `22.07`.
   * Notably, PostgreSQL **intentionally retains `Seq Scan` on `fct_order_items`** even though `idx_fct_items_status_date_prod` exists. Because the Q1 2017 delivered predicate matches **5,668 out of 11,192 rows (50.6% selectivity)**, PostgreSQL's cost-based optimizer recognizes that scanning 340 contiguous heap pages sequentially is cheaper than traversing a B-tree index for over half the table.
2. **Estimated vs. Actual Row Counts:**
   * After running `ANALYZE`, PostgreSQL's cardinality estimates closely match reality:
     * `dim_products` filter (`product_category_name = 'beleza_saude'`): estimated **331 rows** vs. actual **331 rows** (exact).
     * `fct_order_items` filter: estimated **5,641 rows** vs. actual **5,668 rows** (`0.48%` variance).
     * Joined stream before aggregation: estimated **355 rows** vs. actual **444 rows** (because `beleza_saude` items appear slightly more frequently in Q1 2017 than uniform independence assumes).
     * Final grouped states: estimated **19 groups** vs. actual **9 seller states**.
3. **Buffer Caching Behavior Across Runs:**
   * Every `EXPLAIN (ANALYZE, BUFFERS)` plan reports `Buffers: shared hit=429` (Version 1) and `Buffers: shared hit=362` (Version 2) with **zero `shared read` disk blocks**. Because the entire mart schema (`~3.4 MB`) resides comfortably inside PostgreSQL's `shared_buffers` (128 MB default), all page fetches are served directly from RAM, yielding sub-2ms execution times and minor run-to-run variance (`2.012 ms` $\rightarrow$ `1.889 ms` $\rightarrow$ `1.898 ms` in Version 1; `1.865 ms` $\rightarrow$ `1.793 ms` $\rightarrow$ `1.741 ms` in Version 2).
4. **Small-Data Limitations:**
   * On the deterministic 10,000-order subset (`11,192` line items), total execution time improves modestly from **1.933 ms** to **1.800 ms** (`-6.9%` wall-clock time, `-15.6%` buffer hits) because CPU sorting (`quicksort` for `COUNT(DISTINCT order_id)` and final `ORDER BY`) dominates once I/O is entirely memory-resident. In a production Olist warehouse scaled to 10M+ line items spanning multiple years (where a single quarter represents $<5\%$ selectivity and tables exceed RAM), `idx_fct_items_status_date_prod` would switch from `Seq Scan` to an `Index Only Scan`, avoiding millions of disk page reads.