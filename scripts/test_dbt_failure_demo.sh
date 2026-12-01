#!/usr/bin/env bash
set -euo pipefail

echo "=== 1. Baseline: verify dbt build passes on valid data ==="
uv run dbt build --project-dir dbt --profiles-dir dbt

echo "=== 2. Insert deliberate invalid row (unknown order_status='corrupted_status') ==="
docker compose exec -T postgres psql -U "${DB_USER:-postgres}" -d "${DB_NAME:-olist_db}" <<'SQL'
ALTER TABLE public.orders DROP CONSTRAINT chk_order_status;
INSERT INTO public.customer_accounts (customer_unique_id)
VALUES ('bad_unique_999999999999999999999') ON CONFLICT DO NOTHING;
INSERT INTO public.customers (customer_id, customer_unique_id, zip_code_prefix)
SELECT 'bad_cust_99999999999999999999999', 'bad_unique_999999999999999999999', zip_code_prefix
FROM public.locations LIMIT 1
ON CONFLICT DO NOTHING;
INSERT INTO public.orders (
    order_id, customer_id, order_status, order_purchase_timestamp, order_estimated_delivery_date
) VALUES (
    'bad_test_order_99999999999999999',
    'bad_cust_99999999999999999999999',
    'corrupted_status',
    TIMESTAMP '2017-01-01 00:00:00',
    TIMESTAMP '2017-01-10 00:00:00'
) ON CONFLICT DO NOTHING;
INSERT INTO public.order_items (
    order_id, order_item_id, product_id, seller_id, shipping_limit_date, price, freight_value
)
SELECT
    'bad_test_order_99999999999999999', 1, p.product_id, s.seller_id,
    TIMESTAMP '2017-01-05 00:00:00', 50.00, 10.00
FROM public.products p CROSS JOIN public.sellers s LIMIT 1;
SQL

echo "=== 3. Run dbt build (expecting accepted_values test failure) ==="
if uv run dbt build --project-dir dbt --profiles-dir dbt; then
    echo "ERROR: Expected dbt test to fail!"
    exit 1
else
    echo "SUCCESS: dbt caught the deliberate invalid row as expected."
fi

echo "=== 4. Clean up invalid fixture and restore DDL constraint ==="
docker compose exec -T postgres psql -U "${DB_USER:-postgres}" -d "${DB_NAME:-olist_db}" <<'SQL'
DELETE FROM public.orders WHERE order_id = 'bad_test_order_99999999999999999';
DELETE FROM public.customers WHERE customer_id = 'bad_cust_99999999999999999999999';
DELETE FROM public.customer_accounts WHERE customer_unique_id = 'bad_unique_999999999999999999999';
ALTER TABLE public.orders ADD CONSTRAINT chk_order_status CHECK (
    order_status IN ('created', 'approved', 'invoiced', 'processing', 'shipped', 'delivered', 'unavailable', 'canceled')
);
SQL

echo "=== 5. Re-run dbt build to confirm full recovery ==="
uv run dbt build --project-dir dbt --profiles-dir dbt
