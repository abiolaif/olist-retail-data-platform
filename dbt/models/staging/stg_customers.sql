SELECT
    c.customer_id,
    c.customer_unique_id,
    c.zip_code_prefix AS customer_zip_code_prefix,
    l.city AS customer_city,
    l.state AS customer_state
FROM {{ source('olist_raw', 'customers') }} AS c
INNER JOIN {{ source('olist_raw', 'locations') }} AS l
    ON c.zip_code_prefix = l.zip_code_prefix