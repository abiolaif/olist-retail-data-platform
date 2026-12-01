
  
    

  create  table "olist_db"."analytics_marts"."dim_sellers__dbt_tmp"
  
  
    as
  
  (
    SELECT
    seller_id,
    seller_zip_code_prefix,
    seller_city,
    seller_state
FROM "olist_db"."analytics_staging"."stg_sellers"
  );
  