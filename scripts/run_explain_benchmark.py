import os
import re
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()
url = (
    f"postgresql+psycopg2://{os.environ['DB_USER']}:{os.environ['DB_PASSWORD']}"
    f"@{os.environ.get('DB_HOST', 'localhost')}:{os.environ.get('DB_PORT', '5432')}/{os.environ['DB_NAME']}"
)
engine = create_engine(url, future=True)

QUERY = Path("sql/explain_benchmark.sql").read_text()


def run_three_times(conn, label: str):
    print(f"\n==================== {label} ====================")
    times = []
    rows_snapshot = None
    last_plan = ""
    for run in range(1, 4):
        result_rows = conn.execute(text(QUERY)).fetchall()
        if rows_snapshot is None:
            rows_snapshot = result_rows
        else:
            assert result_rows == rows_snapshot, "Result mismatch across runs!"

        plan_lines = [r[0] for r in conn.execute(text(f"EXPLAIN (ANALYZE, BUFFERS) {QUERY}")).fetchall()]
        last_plan = "\n".join(plan_lines)
        m = re.search(r"Execution Time:\s+([0-9.]+)\s+ms", last_plan)
        exec_ms = float(m.group(1)) if m else -1.0
        times.append(exec_ms)
        print(f"Run {run} Execution Time: {exec_ms:.3f} ms")
    print(f"Average Execution Time: {sum(times)/len(times):.3f} ms | Returned Rows: {len(rows_snapshot)}")
    print("\n--- Full Plan (Run 3) ---")
    print(last_plan)
    return rows_snapshot, times


with engine.begin() as conn:
    conn.execute(text("DROP INDEX IF EXISTS analytics_marts.idx_fct_items_status_date_prod;"))
    conn.execute(text("DROP INDEX IF EXISTS analytics_marts.idx_dim_products_category;"))
    conn.execute(text("ANALYZE analytics_marts.fct_order_items;"))
    conn.execute(text("ANALYZE analytics_marts.dim_products;"))
    conn.execute(text("ANALYZE analytics_marts.dim_sellers;"))

with engine.connect() as conn:
    rows_v1, times_v1 = run_three_times(conn, "VERSION 1: BASELINE (NO MART INDEXES)")

with engine.begin() as conn:
    conn.execute(text("""
        CREATE INDEX idx_fct_items_status_date_prod
        ON analytics_marts.fct_order_items (order_status, order_purchase_date, product_id)
        INCLUDE (seller_id, order_id, item_price, actual_delivery_days);
    """))
    conn.execute(text("""
        CREATE INDEX idx_dim_products_category
        ON analytics_marts.dim_products (product_category_name, product_id);
    """))
    conn.execute(text("ANALYZE analytics_marts.fct_order_items;"))
    conn.execute(text("ANALYZE analytics_marts.dim_products;"))

with engine.connect() as conn:
    rows_v2, times_v2 = run_three_times(conn, "VERSION 2: COMPOSITE COVERING INDEXES")

assert rows_v1 == rows_v2, "ERROR: Version 1 and Version 2 query results differ!"
print("\nVERIFIED: Version 1 and Version 2 produced 100% identical result sets.")
