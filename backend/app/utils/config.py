from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    DOCS_ENABLED: bool = True

    DB_USERNAME: str = "root"
    DB_PASS: str = ""
    DB_HOST: str = "127.0.0.1"
    DB_PORT: int = 3306
    DB_NAME: str = "aiops"
    TEST_DB_NAME: str = "aiops_test"

    SECRET_KEY: SecretStr = Field(min_length=32)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_MINUTES: int = 15
    REFRESH_TOKEN_DAYS: int = 7
    RESET_TOKEN_MINUTES: int = 30
    INVITE_DAYS: int = 7

    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    ALLOWED_HOSTS: list[str] = ["*"]
    TRUSTED_PROXIES: list[str] = ["127.0.0.1"]

    REDIS_URL: str | None = None
    RATE_LIMIT_ENABLED: bool = True

    FRONTEND_URL: str = "http://localhost:3000"
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: SecretStr | None = None
    SMTP_TLS: bool = True
    SMTP_FROM: str = "AI Ops <no-reply@aiops.uz>"

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    def database_url(self, driver: str = "mysql+aiomysql", name: str | None = None) -> URL:
        return URL.create(
            driver,
            username=self.DB_USERNAME,
            password=self.DB_PASS,
            host=self.DB_HOST,
            port=self.DB_PORT,
            database=self.DB_NAME if name is None else name,
            query={"charset": "utf8mb4"},
        )

    @model_validator(mode="after")
    def check_production(self):
        if self.ALGORITHM not in ("HS256", "HS384", "HS512"):
            raise ValueError("ALGORITHM must be HS256, HS384 or HS512")
        if not self.is_production:
            return self
        if self.DEBUG:
            raise ValueError("DEBUG must be false in production")
        if "*" in self.TRUSTED_PROXIES:
            raise ValueError("TRUSTED_PROXIES must list the real proxy addresses in production, not '*'")
        if "*" in self.ALLOWED_HOSTS:
            raise ValueError("ALLOWED_HOSTS must list the API domains in production, not '*'")
        if "*" in self.CORS_ORIGINS:
            raise ValueError("CORS_ORIGINS must list the frontend domains in production, not '*'")
        if not self.REDIS_URL:
            raise ValueError("REDIS_URL is required in production: rate limits must be shared between workers")
        if not self.SMTP_HOST:
            raise ValueError("SMTP_HOST is required in production to send password reset and invite emails")
        return self


settings = Settings()
