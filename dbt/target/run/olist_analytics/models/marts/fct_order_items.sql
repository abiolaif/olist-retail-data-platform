
  
    

  create  table "olist_db"."analytics_marts"."fct_order_items__dbt_tmp"
  
  
    as
  
  (
    SELECT
    oi.order_id,
    oi.order_item_id,
    o.customer_id,
    oi.product_id,
    oi.seller_id,
    o.order_purchase_date,
    o.order_purchase_month,
    o.order_purchase_timestamp,
    o.order_status,
    oi.shipping_limit_date,
    oi.item_price,
    oi.freight_value,
    oi.total_item_amount,
    o.actual_delivery_days,
    o.is_delivered_on_time
FROM "olist_db"."analytics_staging"."stg_order_items" AS oi
INNER JOIN "olist_db"."analytics_staging"."stg_orders" AS o
    ON oi.order_id = o.order_id
  );
  