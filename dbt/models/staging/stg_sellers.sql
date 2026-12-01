SELECT
    s.seller_id,
    s.zip_code_prefix AS seller_zip_code_prefix,
    l.city AS seller_city,
    l.state AS seller_state
FROM {{ source('olist_raw', 'sellers') }} AS s
INNER JOIN {{ source('olist_raw', 'locations') }} AS l
    ON s.zip_code_prefix = l.zip_code_prefix