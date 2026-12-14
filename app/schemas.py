from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = Field(examples=["ok"])
    database: str = Field(examples=["connected"])


class CategoryMonthlyRecord(BaseModel):
    year_month: str = Field(examples=["2017-05"])
    product_category_name: str = Field(examples=["informatica_acessorios"])
    order_count: int = Field(examples=[145])
    units_sold: int = Field(examples=[174])
    product_revenue_brl: float = Field(examples=[27719.55])
    freight_share_pct: float | None = Field(examples=[10.75])
    prev_month_revenue_brl: float | None = Field(examples=[19550.16])
    mom_revenue_growth_pct: float | None = Field(examples=[41.79])


class CategoryMonthlyResponse(BaseModel):
    count: int = Field(examples=[1])
    message: str | None = Field(default=None, examples=[None])
    data: list[CategoryMonthlyRecord]


class SellerStateRecord(BaseModel):
    seller_state: str = Field(examples=["SP"])
    state_gmv_rank: int = Field(examples=[1])
    seller_city: str = Field(examples=["barueri"])
    seller_id: str = Field(examples=["7e93a43ef30c4f03f38b393420bc753a"])
    delivered_orders: int = Field(examples=[77])
    total_gmv_brl: float = Field(examples=[49464.65])
    avg_delivery_days: float | None = Field(examples=[14.19])
    on_time_delivery_pct: float | None = Field(examples=[96.1])


class SellerStateResponse(BaseModel):
    count: int = Field(examples=[1])
    message: str | None = Field(default=None, examples=[None])
    data: list[SellerStateRecord]


class CustomerParetoRecord(BaseModel):
    customer_state: str = Field(examples=["SP"])
    unique_buyers: int = Field(examples=[3584])
    total_orders: int = Field(examples=[3660])
    repeat_buyer_orders: int = Field(examples=[154])
    gross_spend_brl: float = Field(examples=[546773.05])
    pct_of_total_spend: float = Field(examples=[33.86])
    cumulative_spend_pct: float = Field(examples=[33.86])


class CustomerParetoResponse(BaseModel):
    count: int = Field(examples=[1])
    message: str | None = Field(default=None, examples=[None])
    data: list[CustomerParetoRecord]
