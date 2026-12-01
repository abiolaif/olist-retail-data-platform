
  create view "olist_db"."analytics_staging"."stg_sellers__dbt_tmp"
    
    
  as (
    SELECT
    s.seller_id,
    s.zip_code_prefix AS seller_zip_code_prefix,
    l.city AS seller_city,
    l.state AS seller_state
FROM "olist_db"."public"."sellers" AS s
INNER JOIN "olist_db"."public"."locations" AS l
    ON s.zip_code_prefix = l.zip_code_prefix
  );