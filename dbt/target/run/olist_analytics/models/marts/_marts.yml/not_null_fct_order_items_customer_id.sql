
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select customer_id
from "olist_db"."analytics_marts"."fct_order_items"
where customer_id is null



  
  
      
    ) dbt_internal_test