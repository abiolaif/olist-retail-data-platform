
  create view "olist_db"."analytics_staging"."stg_customers__dbt_tmp"
    
    
  as (
    SELECT
    c.customer_id,
    c.customer_unique_id,
    c.zip_code_prefix AS customer_zip_code_prefix,
    l.city AS customer_city,
    l.state AS customer_state
FROM "olist_db"."public"."customers" AS c
INNER JOIN "olist_db"."public"."locations" AS l
    ON c.zip_code_prefix = l.zip_code_prefix
  );