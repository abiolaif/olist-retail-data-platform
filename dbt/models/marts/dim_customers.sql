WITH account_stats AS (
    SELECT
        customer_unique_id,
        COUNT(DISTINCT customer_id) AS total_orders_in_subset
    FROM {{ ref('stg_customers') }}
    GROUP BY customer_unique_id
)
SELECT
    c.customer_id,
    c.customer_unique_id,
    c.customer_zip_code_prefix,
    c.customer_city,
    c.customer_state,
    (a.total_orders_in_subset > 1) AS is_repeat_buyer
FROM {{ ref('stg_customers') }} AS c
INNER JOIN account_stats AS a
    ON c.customer_unique_id = a.customer_unique_id