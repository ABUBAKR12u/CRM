from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi_pagination import add_pagination
from slowapi.errors import RateLimitExceeded
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.database.connection import engine
from app.routers.audit import router as audit_router
from app.routers.auth import router as auth_router
from app.routers.branches import router as branches_router
from app.routers.dashboard import router as dashboard_router
from app.routers.departments import router as departments_router
from app.routers.documents import router as documents_router
from app.routers.health import router as health_router
from app.routers.invitations import router as invitations_router
from app.routers.members import router as members_router
from app.routers.organizations import router as organizations_router
from app.routers.profile import router as profile_router
from app.routers.tasks import router as tasks_router
from app.routers.team import router as team_router
from app.utils.config import settings
from app.utils.rate_limiting import limiter_by_ip_address, rate_limit_exceeded_handler

API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(
    title="AI Ops Platform API",
    version="1.0",
    debug=settings.DEBUG,
    docs_url="/docs" if settings.DOCS_ENABLED else None,
    redoc_url=None,
    openapi_url=f"{API_PREFIX}/openapi.json" if settings.DOCS_ENABLED else None,
    lifespan=lifespan,
)

app.state.limiter = limiter_by_ip_address
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

api = APIRouter(prefix=API_PREFIX)
api.include_router(auth_router)
api.include_router(profile_router)
api.include_router(organizations_router)
api.include_router(branches_router)
api.include_router(departments_router)
api.include_router(members_router)
api.include_router(invitations_router)
api.include_router(tasks_router)
api.include_router(team_router)
api.include_router(dashboard_router)
api.include_router(documents_router)
api.include_router(audit_router)
app.include_router(api)
app.include_router(health_router)

add_pagination(app)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith(API_PREFIX):
        response.headers["Cache-Control"] = "no-store"
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept-Language"],
    max_age=600,
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.ALLOWED_HOSTS)
app.add_middleware(ProxyHeadersMiddleware, trusted_hosts=settings.TRUSTED_PROXIES)
