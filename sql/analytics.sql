-- ============================================================================
-- Query 1: Monthly Category Revenue, Freight Share & Month-over-Month Growth
-- Uses: Star-schema joins, aggregation, CTE, and LAG() window function
-- ============================================================================
WITH monthly_category_sales AS (
    SELECT
        d.year_month,
        p.product_category_name,
        COUNT(DISTINCT f.order_id) AS order_count,
        COUNT(*) AS units_sold,
        ROUND(SUM(f.item_price), 2) AS product_revenue_brl,
        ROUND(SUM(f.freight_value), 2) AS freight_revenue_brl,
        ROUND(SUM(f.freight_value) / NULLIF(SUM(f.total_item_amount), 0) * 100, 2) AS freight_share_pct
    FROM analytics_marts.fct_order_items AS f
    INNER JOIN analytics_marts.dim_products AS p
        ON f.product_id = p.product_id
    INNER JOIN analytics_marts.dim_date AS d
        ON f.order_purchase_date = d.date_day
    WHERE f.order_status NOT IN ('canceled', 'unavailable')
    GROUP BY d.year_month, p.product_category_name
)

SELECT
    year_month,
    product_category_name,
    order_count,
    units_sold,
    product_revenue_brl,
    freight_share_pct,
    LAG(product_revenue_brl) OVER (
        PARTITION BY product_category_name
        ORDER BY year_month
    ) AS prev_month_revenue_brl,
    ROUND(
        (product_revenue_brl - LAG(product_revenue_brl) OVER (
            PARTITION BY product_category_name
            ORDER BY year_month
        )) / NULLIF(LAG(product_revenue_brl) OVER (
            PARTITION BY product_category_name
            ORDER BY year_month
        ), 0) * 100,
        2
    ) AS mom_revenue_growth_pct
FROM monthly_category_sales
ORDER BY year_month DESC, product_revenue_brl DESC
LIMIT 25;

-- ============================================================================
-- Query 2: Top Sellers per State by GMV & On-Time Delivery Rate
-- Uses: Star-schema joins, conditional aggregation, CTE, and RANK() window function
-- ============================================================================
WITH seller_performance AS (
    SELECT
        s.seller_state,
        s.seller_city,
        s.seller_id,
        COUNT(DISTINCT f.order_id) AS delivered_orders,
        COUNT(*) AS items_fulfilled,
        ROUND(SUM(f.item_price), 2) AS total_gmv_brl,
        ROUND(AVG(f.actual_delivery_days), 2) AS avg_delivery_days,
        ROUND(
            COUNT(*) FILTER (WHERE f.is_delivered_on_time IS TRUE)::NUMERIC
            / NULLIF(COUNT(*) FILTER (WHERE f.is_delivered_on_time IS NOT NULL), 0) * 100,
            2
        ) AS on_time_delivery_pct
    FROM analytics_marts.fct_order_items AS f
    INNER JOIN analytics_marts.dim_sellers AS s
        ON f.seller_id = s.seller_id
    WHERE f.order_status = 'delivered'
    GROUP BY s.seller_state, s.seller_city, s.seller_id
    HAVING COUNT(DISTINCT f.order_id) >= 5
),

ranked_sellers AS (
    SELECT
        seller_state,
        seller_city,
        seller_id,
        delivered_orders,
        items_fulfilled,
        total_gmv_brl,
        avg_delivery_days,
        on_time_delivery_pct,
        RANK() OVER (
            PARTITION BY seller_state
            ORDER BY total_gmv_brl DESC
        ) AS state_gmv_rank
    FROM seller_performance
)

SELECT
    seller_state,
    state_gmv_rank,
    seller_city,
    seller_id,
    delivered_orders,
    total_gmv_brl,
    avg_delivery_days,
    on_time_delivery_pct
FROM ranked_sellers
WHERE state_gmv_rank <= 3
ORDER BY seller_state ASC, state_gmv_rank ASC;

-- ============================================================================
-- Query 3: Customer State Pareto Analysis (Cumulative GMV Share & Repeat Buyer Mix)
-- Uses: Multi-dimension joins, CTE, and cumulative SUM() OVER window function
-- ============================================================================
WITH state_summary AS (
    SELECT
        c.customer_state,
        COUNT(DISTINCT c.customer_unique_id) AS unique_buyers,
        COUNT(DISTINCT f.order_id) AS total_orders,
        COUNT(DISTINCT f.order_id) FILTER (WHERE c.is_repeat_buyer) AS repeat_buyer_orders,
        ROUND(SUM(f.total_item_amount), 2) AS gross_spend_brl
    FROM analytics_marts.fct_order_items AS f
    INNER JOIN analytics_marts.dim_customers AS c
        ON f.customer_id = c.customer_id
    WHERE f.order_status NOT IN ('canceled', 'unavailable')
    GROUP BY c.customer_state
)

SELECT
    customer_state,
    unique_buyers,
    total_orders,
    repeat_buyer_orders,
    gross_spend_brl,
    ROUND(
        gross_spend_brl / SUM(gross_spend_brl) OVER () * 100,
        2
    ) AS pct_of_total_spend,
    ROUND(
        SUM(gross_spend_brl) OVER (
            ORDER BY gross_spend_brl DESC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) / SUM(gross_spend_brl) OVER () * 100,
        2
    ) AS cumulative_spend_pct
FROM state_summary
ORDER BY gross_spend_brl DESC;
