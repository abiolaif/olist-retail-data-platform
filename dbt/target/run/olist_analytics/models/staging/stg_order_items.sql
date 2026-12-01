
  create view "olist_db"."analytics_staging"."stg_order_items__dbt_tmp"
    
    
  as (
    SELECT
    order_id,
    order_item_id,
    product_id,
    seller_id,
    shipping_limit_date,
    price::NUMERIC(10, 2) AS item_price,
    freight_value::NUMERIC(10, 2) AS freight_value,
    (price + freight_value)::NUMERIC(10, 2) AS total_item_amount
FROM "olist_db"."public"."order_items"
  );