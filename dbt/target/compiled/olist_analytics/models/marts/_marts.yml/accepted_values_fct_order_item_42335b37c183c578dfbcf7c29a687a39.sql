
    
    

with all_values as (

    select
        order_status as value_field,
        count(*) as n_records

    from "olist_db"."analytics_marts"."fct_order_items"
    group by order_status

)

select *
from all_values
where value_field not in (
    'created','approved','invoiced','processing','shipped','delivered','unavailable','canceled'
)


