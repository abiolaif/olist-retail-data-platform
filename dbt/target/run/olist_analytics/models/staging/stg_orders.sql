
  create view "olist_db"."analytics_staging"."stg_orders__dbt_tmp"
    
    
  as (
    SELECT
    order_id,
    customer_id,
    LOWER(TRIM(order_status)) AS order_status,
    order_purchase_timestamp,
    DATE_TRUNC('month', order_purchase_timestamp)::DATE AS order_purchase_month,
    order_purchase_timestamp::DATE AS order_purchase_date,
    order_approved_at,
    order_delivered_carrier_date,
    order_delivered_customer_date,
    order_estimated_delivery_date,
    CASE
        WHEN order_delivered_customer_date IS NOT NULL
         AND order_delivered_customer_date >= order_purchase_timestamp
        THEN ROUND(
            EXTRACT(EPOCH FROM (order_delivered_customer_date - order_purchase_timestamp)) / 86400.0,
            2
        )
        ELSE NULL
    END AS actual_delivery_days,
    CASE
        WHEN order_delivered_customer_date IS NOT NULL
        THEN (order_delivered_customer_date::DATE <= order_estimated_delivery_date::DATE)
        ELSE NULL
    END AS is_delivered_on_time
FROM "olist_db"."public"."orders"
  );