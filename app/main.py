import logging

from fastapi import Depends, FastAPI, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError

from app.db import get_db_connection
from app.schemas import (
    CategoryMonthlyResponse,
    CustomerParetoResponse,
    HealthResponse,
    SellerStateResponse,
)

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Olist Commerce Analytical API (EAS 550)",
    description=(
        "Read-only analytical REST service powered by PostgreSQL (`analytics_marts` star schema). "
        "Provides category revenue & MoM growth, top sellers by state with delivery SLAs, "
        "and customer state Pareto spend concentration."
    ),
    version="1.0.0",
)


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(_request: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.error("Database query error: %s", type(exc).__name__)
    return JSONResponse(
        status_code=503,
        content={"detail": "Analytical database is temporarily unavailable. Please try again later."},
    )


@app.exception_handler(Exception)
async def generic_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled application error: %s", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred."},
    )


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {
        "service": "Olist Commerce Analytical API",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", response_model=HealthResponse, tags=["System"])
def health_check(conn: Connection = Depends(get_db_connection)) -> HealthResponse:
    """Verify live read-only connectivity to PostgreSQL."""
    conn.execute(text("SELECT 1"))
    return HealthResponse(status="ok", database="connected")


@app.get(
    "/api/v1/categories/monthly-performance",
    response_model=CategoryMonthlyResponse,
    tags=["Analytics"],
    summary="Monthly category revenue, freight share, and MoM growth",
)
def get_category_monthly_performance(
    year_month: str | None = Query(
        default=None,
        pattern=r"^\d{4}-\d{2}$",
        description="Filter by purchase month in YYYY-MM format (e.g., 2017-05).",
        examples=["2017-05"],
    ),
    category: str | None = Query(
        default=None,
        min_length=1,
        max_length=100,
        description="Filter by exact product_category_name (e.g., beleza_saude).",
        examples=["beleza_saude"],
    ),
    limit: int = Query(
        default=25,
        ge=1,
        le=100,
        description="Maximum number of rows to return (1–100).",
    ),
    conn: Connection = Depends(get_db_connection),
) -> CategoryMonthlyResponse:
    sql = text(
        """
        WITH monthly_category_sales AS (
            SELECT
                d.year_month,
                p.product_category_name,
                COUNT(DISTINCT f.order_id) AS order_count,
                COUNT(*) AS units_sold,
                ROUND(SUM(f.item_price), 2) AS product_revenue_brl,
                ROUND(
                    SUM(f.freight_value) / NULLIF(SUM(f.total_item_amount), 0) * 100,
                    2
                ) AS freight_share_pct
            FROM analytics_marts.fct_order_items AS f
            INNER JOIN analytics_marts.dim_products AS p
                ON f.product_id = p.product_id
            INNER JOIN analytics_marts.dim_date AS d
                ON f.order_purchase_date = d.date_day
            WHERE f.order_status NOT IN ('canceled', 'unavailable')
            GROUP BY d.year_month, p.product_category_name
        ),
        with_mom AS (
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
        )
        SELECT
            year_month,
            product_category_name,
            order_count,
            units_sold,
            product_revenue_brl::DOUBLE PRECISION AS product_revenue_brl,
            freight_share_pct::DOUBLE PRECISION AS freight_share_pct,
            prev_month_revenue_brl::DOUBLE PRECISION AS prev_month_revenue_brl,
            mom_revenue_growth_pct::DOUBLE PRECISION AS mom_revenue_growth_pct
        FROM with_mom
        WHERE (:year_month IS NULL OR year_month = :year_month)
          AND (:category IS NULL OR product_category_name = :category)
        ORDER BY year_month DESC, product_revenue_brl DESC
        LIMIT :limit
        """
    )
    rows = conn.execute(
        sql,
        {"year_month": year_month, "category": category, "limit": limit},
    ).mappings().all()

    data = [dict(r) for r in rows]
    msg = None if data else "No category performance records matched the provided filters."
    return CategoryMonthlyResponse(count=len(data), message=msg, data=data)


@app.get(
    "/api/v1/sellers/top-by-state",
    response_model=SellerStateResponse,
    tags=["Analytics"],
    summary="Top sellers per state by GMV and on-time delivery SLA",
)
def get_top_sellers_by_state(
    state: str | None = Query(
        default=None,
        pattern=r"^[A-Z]{2}$",
        description="Optional 2-letter uppercase Brazilian state code (e.g., SP, RJ, PR).",
        examples=["SP"],
    ),
    min_orders: int = Query(
        default=5,
        ge=1,
        le=1000,
        description="Minimum delivered orders required for a seller to qualify.",
    ),
    top_n: int = Query(
        default=3,
        ge=1,
        le=10,
        description="Maximum ranked sellers returned per state (1–10).",
    ),
    conn: Connection = Depends(get_db_connection),
) -> SellerStateResponse:
    sql = text(
        """
        WITH seller_performance AS (
            SELECT
                s.seller_state,
                s.seller_city,
                s.seller_id,
                COUNT(DISTINCT f.order_id) AS delivered_orders,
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
              AND (:state IS NULL OR s.seller_state = :state)
            GROUP BY s.seller_state, s.seller_city, s.seller_id
            HAVING COUNT(DISTINCT f.order_id) >= :min_orders
        ),
        ranked_sellers AS (
            SELECT
                seller_state,
                seller_city,
                seller_id,
                delivered_orders,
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
            total_gmv_brl::DOUBLE PRECISION AS total_gmv_brl,
            avg_delivery_days::DOUBLE PRECISION AS avg_delivery_days,
            on_time_delivery_pct::DOUBLE PRECISION AS on_time_delivery_pct
        FROM ranked_sellers
        WHERE state_gmv_rank <= :top_n
        ORDER BY seller_state ASC, state_gmv_rank ASC
        """
    )
    rows = conn.execute(
        sql,
        {"state": state, "min_orders": min_orders, "top_n": top_n},
    ).mappings().all()

    data = [dict(r) for r in rows]
    msg = None if data else "No sellers matched the provided state and minimum order threshold."
    return SellerStateResponse(count=len(data), message=msg, data=data)


@app.get(
    "/api/v1/customers/state-pareto",
    response_model=CustomerParetoResponse,
    tags=["Analytics"],
    summary="Customer state Pareto analysis (cumulative spend share & repeat buyers)",
)
def get_customer_state_pareto(
    min_spend_brl: float = Query(
        default=0.0,
        ge=0.0,
        description="Filter states with gross spend greater than or equal to this BRL threshold.",
        examples=[10000.0],
    ),
    conn: Connection = Depends(get_db_connection),
) -> CustomerParetoResponse:
    sql = text(
        """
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
        ),
        pareto AS (
            SELECT
                customer_state,
                unique_buyers,
                total_orders,
                repeat_buyer_orders,
                gross_spend_brl,
                ROUND(
                    gross_spend_brl / NULLIF(SUM(gross_spend_brl) OVER (), 0) * 100,
                    2
                ) AS pct_of_total_spend,
                ROUND(
                    SUM(gross_spend_brl) OVER (
                        ORDER BY gross_spend_brl DESC
                        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                    ) / NULLIF(SUM(gross_spend_brl) OVER (), 0) * 100,
                    2
                ) AS cumulative_spend_pct
            FROM state_summary
        )
        SELECT
            customer_state,
            unique_buyers,
            total_orders,
            repeat_buyer_orders,
            gross_spend_brl::DOUBLE PRECISION AS gross_spend_brl,
            pct_of_total_spend::DOUBLE PRECISION AS pct_of_total_spend,
            cumulative_spend_pct::DOUBLE PRECISION AS cumulative_spend_pct
        FROM pareto
        WHERE gross_spend_brl >= :min_spend_brl
        ORDER BY gross_spend_brl DESC
        """
    )
    rows = conn.execute(sql, {"min_spend_brl": min_spend_brl}).mappings().all()

    data = [dict(r) for r in rows]
    msg = None if data else "No customer states matched the minimum spend threshold."
    return CustomerParetoResponse(count=len(data), message=msg, data=data)
