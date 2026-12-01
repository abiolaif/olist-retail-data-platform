
  create view "olist_db"."analytics_staging"."stg_products__dbt_tmp"
    
    
  as (
    SELECT
    product_id,
    COALESCE(NULLIF(TRIM(product_category_name), ''), 'uncategorized') AS product_category_name,
    product_name_length,
    product_description_length,
    product_photos_qty,
    product_weight_g,
    product_length_cm,
    product_height_cm,
    product_width_cm,
    CASE
        WHEN product_length_cm IS NOT NULL
         AND product_height_cm IS NOT NULL
         AND product_width_cm IS NOT NULL
        THEN (product_length_cm * product_height_cm * product_width_cm)
        ELSE NULL
    END AS product_volume_cm3
FROM "olist_db"."public"."products"
  );