
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  SELECT
    order_id,
    order_item_id,
    item_price,
    freight_value,
    total_item_amount
FROM "olist_db"."analytics_marts"."fct_order_items"
WHERE item_price < 0
   OR freight_value < 0
   OR total_item_amount <> (item_price + freight_value)
  
  
      
    ) dbt_internal_test