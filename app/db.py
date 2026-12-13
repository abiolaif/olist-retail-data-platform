from collections.abc import Generator
from urllib.parse import quote_plus

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Connection, Engine

from app.config import settings


def build_readonly_url() -> str:
    user = quote_plus(settings.app_db_user)
    password = quote_plus(settings.app_db_password)
    return (
        f"postgresql+psycopg2://{user}:{password}"
        f"@{settings.db_host}:{settings.db_port}/{settings.db_name}"
    )


engine: Engine = create_engine(
    build_readonly_url(),
    pool_size=settings.pool_size,
    max_overflow=settings.max_overflow,
    pool_timeout=settings.pool_timeout,
    pool_pre_ping=True,
    connect_args={"sslmode": settings.db_sslmode},
    future=True,
)


@event.listens_for(engine, "connect")
def set_readonly_session(dbapi_connection, _connection_record) -> None:
    """Enforce read-only transactions and a 10s statement timeout at the session level."""
    cursor = dbapi_connection.cursor()
    cursor.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY;")
    cursor.execute("SET statement_timeout = '10s';")
    cursor.close()


def get_db_connection() -> Generator[Connection, None, None]:
    with engine.connect() as conn:
        yield conn