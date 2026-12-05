import time

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from limits import parse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.utils.config import settings

limiter_by_ip_address = Limiter(
    key_func=get_remote_address,
    storage_uri=settings.REDIS_URL or "memory://",
    enabled=settings.RATE_LIMIT_ENABLED,
)

LOGIN_BY_IP = parse("20/15 minutes")
LOGIN_BY_ACCOUNT = parse("5/15 minutes")


async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    retry_after = exc.limit.limit.get_expiry() if exc.limit else 60
    return JSONResponse({"detail": "rate_limited"}, status_code=429, headers={"Retry-After": str(retry_after)})


def login_checks(ip: str, email: str):
    return ((LOGIN_BY_IP, ip), (LOGIN_BY_ACCOUNT, email))


def check_login_limit(ip: str, email: str) -> None:
    if not limiter_by_ip_address.enabled:
        return
    storage = limiter_by_ip_address.limiter
    for item, key in login_checks(ip, email):
        if not storage.test(item, "login", key):
            reset_at = storage.get_window_stats(item, "login", key).reset_time
            retry_after = max(int(reset_at - time.time()), 1)
            raise HTTPException(429, "rate_limited", headers={"Retry-After": str(retry_after)})


def record_login_failure(ip: str, email: str) -> None:
    if limiter_by_ip_address.enabled:
        for item, key in login_checks(ip, email):
            limiter_by_ip_address.limiter.hit(item, "login", key)


def clear_login_failures(email: str) -> None:
    if limiter_by_ip_address.enabled:
        limiter_by_ip_address.limiter.clear(LOGIN_BY_ACCOUNT, "login", email)
