from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from psycopg.errors import ConnectionTimeout
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError, TimeoutError as PoolTimeout
from sqlalchemy.orm import Session
from ...db import get_db

router = APIRouter()

@router.get("/api/health")
def health(db: Session = Depends(get_db)):
    stage = "connection"
    try:
        db.connection()
        stage = "query"
        db.execute(select(1))
    except SQLAlchemyError as exc:
        original = getattr(exc, "orig", None)
        if isinstance(exc, PoolTimeout):
            reason = "pool_timeout"
        elif isinstance(original, ConnectionTimeout):
            reason = "connection_timeout"
        elif getattr(original, "sqlstate", None) == "28P01":
            reason = "authentication_failed"
        else:
            reason = stage + "_failed"
        return JSONResponse(status_code=503, content={
            "status": "unavailable", "database": reason
        })
    return {"status":"ok", "database":"ok"}
