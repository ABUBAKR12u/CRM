import pytest
from pydantic import ValidationError

from app.utils.config import Settings

SECURE = {
    "ENVIRONMENT": "production",
    "SECRET_KEY": "x" * 40,
    "CORS_ORIGINS": ["https://app.aiops.uz"],
    "ALLOWED_HOSTS": ["api.aiops.uz"],
    "TRUSTED_PROXIES": ["10.0.0.2"],
    "REDIS_URL": "redis://redis:6379/0",
    "SMTP_HOST": "smtp.aiops.uz",
}


def build(**overrides):
    return Settings(_env_file=None, **{**SECURE, **overrides})


def test_secure_production_settings_are_accepted():
    assert build().is_production


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("DEBUG", True),
        ("TRUSTED_PROXIES", ["*"]),
        ("ALLOWED_HOSTS", ["*"]),
        ("CORS_ORIGINS", ["*"]),
        ("REDIS_URL", None),
        ("SMTP_HOST", None),
        ("SECRET_KEY", "short"),
        ("ALGORITHM", "none"),
    ],
)
def test_insecure_production_settings_are_rejected(field, value):
    with pytest.raises(ValidationError):
        build(**{field: value})


def test_development_allows_local_defaults():
    settings = Settings(_env_file=None, SECRET_KEY="x" * 40)
    assert not settings.is_production and settings.TRUSTED_PROXIES == ["127.0.0.1"]
