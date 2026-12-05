from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database.Base import MyDb

router = APIRouter(tags=["Health"], prefix="/health")


@router.get("/live")
async def live():
    return {"status": "ok"}


@router.get("/ready")
async def ready(db: MyDb):
    try:
        await db.execute(text("SELECT 1"))
    except SQLAlchemyError, OSError:
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return {"status": "ok"}
