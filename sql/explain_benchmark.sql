SELECT
    p.product_category_name,
    s.seller_state,
    COUNT(DISTINCT f.order_id) AS orders_cnt,
    COUNT(*) AS items_cnt,
    ROUND(SUM(f.item_price), 2) AS total_price,
    ROUND(AVG(f.actual_delivery_days), 2) AS avg_delivery_days
FROM analytics_marts.fct_order_items AS f
INNER JOIN analytics_marts.dim_products AS p
    ON f.product_id = p.product_id
INNER JOIN analytics_marts.dim_sellers AS s
    ON f.seller_id = s.seller_id
WHERE
    f.order_status = 'delivered'
    AND f.order_purchase_date BETWEEN DATE '2017-01-01' AND DATE '2017-03-31'
    AND p.product_category_name = 'beleza_saude'
GROUP BY p.product_category_name, s.seller_state
ORDER BY total_price DESC;
