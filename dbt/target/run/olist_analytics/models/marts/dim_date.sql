
  
    

  create  table "olist_db"."analytics_marts"."dim_date__dbt_tmp"
  
  
    as
  
  (
    WITH bounds AS (
    SELECT
        MIN(order_purchase_date) AS min_date,
        MAX(order_purchase_date) AS max_date
    FROM "olist_db"."analytics_staging"."stg_orders"
),
spine AS (
    SELECT GENERATE_SERIES(min_date, max_date, INTERVAL '1 day')::DATE AS date_day
    FROM bounds
)
SELECT
    date_day,
    EXTRACT(YEAR FROM date_day)::INT AS year_num,
    EXTRACT(QUARTER FROM date_day)::INT AS quarter_num,
    EXTRACT(MONTH FROM date_day)::INT AS month_num,
    TO_CHAR(date_day, 'YYYY-MM') AS year_month,
    TO_CHAR(date_day, 'Month') AS month_name,
    EXTRACT(ISODOW FROM date_day)::INT AS day_of_week,
    (EXTRACT(ISODOW FROM date_day) IN (6, 7)) AS is_weekend
FROM spine
  );
  