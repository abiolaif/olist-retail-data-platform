
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  WITH stats AS (
    SELECT
        COUNT(*) AS fact_rows,
        COUNT(DISTINCT order_id) AS order_rows
    FROM "olist_db"."analytics_marts"."fct_order_items"
)
SELECT *
FROM stats
WHERE fact_rows = 0
   OR (order_rows = 10000 AND fact_rows <> 11192)
  
  
      
    ) dbt_internal_test