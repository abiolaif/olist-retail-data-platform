
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select order_purchase_date
from "olist_db"."analytics_marts"."fct_order_items"
where order_purchase_date is null



  
  
      
    ) dbt_internal_test