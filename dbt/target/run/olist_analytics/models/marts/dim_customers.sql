
  
    

  create  table "olist_db"."analytics_marts"."dim_customers__dbt_tmp"
  
  
    as
  
  (
    WITH account_stats AS (
    SELECT
        customer_unique_id,
        COUNT(DISTINCT customer_id) AS total_orders_in_subset
    FROM "olist_db"."analytics_staging"."stg_customers"
    GROUP BY customer_unique_id
)
SELECT
    c.customer_id,
    c.customer_unique_id,
    c.customer_zip_code_prefix,
    c.customer_city,
    c.customer_state,
    (a.total_orders_in_subset > 1) AS is_repeat_buyer
FROM "olist_db"."analytics_staging"."stg_customers" AS c
INNER JOIN account_stats AS a
    ON c.customer_unique_id = a.customer_unique_id
  );
  