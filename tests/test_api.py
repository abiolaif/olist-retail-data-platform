import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, ProgrammingError

from app.db import engine, get_db_connection
from app.main import app

client = TestClient(app)


def test_health_and_openapi_docs() -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "database": "connected"}

    docs = client.get("/docs")
    assert docs.status_code == 200

    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    assert "/api/v1/categories/monthly-performance" in schema.json()["paths"]


def test_category_performance_filtering_and_validation() -> None:
    resp = client.get("/api/v1/categories/monthly-performance?limit=5")
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] > 0
    assert len(body["data"]) <= 5

    # Parameter filter dynamically changes SQL result set
    target_category = body["data"][0]["product_category_name"]
    filtered = client.get(f"/api/v1/categories/monthly-performance?category={target_category}")
    assert filtered.status_code == 200
    assert filtered.json()["count"] >= 1
    assert all(r["product_category_name"] == target_category for r in filtered.json()["data"])

    # Empty result handled cleanly without errors
    empty = client.get("/api/v1/categories/monthly-performance?category=does_not_exist_xyz")
    assert empty.status_code == 200
    assert empty.json()["count"] == 0
    assert empty.json()["data"] == []
    assert empty.json()["message"] is not None

    # Invalid YYYY-MM format returns 422
    invalid = client.get("/api/v1/categories/monthly-performance?year_month=2017/05")
    assert invalid.status_code == 422


def test_top_sellers_by_state_and_validation() -> None:
    resp = client.get("/api/v1/sellers/top-by-state?min_orders=1&top_n=2")
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] > 0

    target_state = body["data"][0]["seller_state"]
    filtered = client.get(f"/api/v1/sellers/top-by-state?state={target_state}&min_orders=1&top_n=1")
    assert filtered.status_code == 200
    assert filtered.json()["count"] >= 1
    assert all(r["seller_state"] == target_state for r in filtered.json()["data"])

    # Invalid lowercase state code returns 422
    invalid = client.get("/api/v1/sellers/top-by-state?state=sp")
    assert invalid.status_code == 422


def test_customer_state_pareto_and_empty_threshold() -> None:
    resp = client.get("/api/v1/customers/state-pareto?min_spend_brl=0")
    assert resp.status_code == 200
    assert resp.json()["count"] > 0

    empty = client.get("/api/v1/customers/state-pareto?min_spend_brl=999999999")
    assert empty.status_code == 200
    assert empty.json()["count"] == 0
    assert empty.json()["data"] == []


def test_database_error_hides_secrets_and_tracebacks() -> None:
    def broken_db():
        raise OperationalError("SELECT 1", {}, Exception("FATAL: password authentication failed for secret_pw_999"))

    app.dependency_overrides[get_db_connection] = broken_db
    try:
        resp = client.get("/health")
        assert resp.status_code == 503
        text_body = resp.text
        assert "secret_pw_999" not in text_body
        assert "Traceback" not in text_body
    finally:
        app.dependency_overrides.clear()


def test_readonly_role_blocks_raw_schema_and_writes() -> None:
    with engine.connect() as conn:
        with pytest.raises(ProgrammingError):
            conn.execute(text("SELECT COUNT(*) FROM public.orders"))
        conn.rollback()

        with pytest.raises((ProgrammingError, OperationalError)):
            conn.execute(text("DELETE FROM analytics_marts.fct_order_items WHERE 1 = 0"))
        conn.rollback()
