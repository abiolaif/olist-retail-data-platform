from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "olist_db"
    app_db_user: str = "olist_reader"
    app_db_password: str = "changeme_readonly"
    db_sslmode: str = "prefer"  # Use 'require' in hosted production (Render/Neon)

    pool_size: int = 5
    max_overflow: int = 5
    pool_timeout: int = 10


settings = Settings()