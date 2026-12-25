from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError

async def handle_integrity_error(request, error):
    return JSONResponse(status_code=409, content={"detail":"Record conflicts with existing data"})

async def handle_database_unavailable(request, error):
    return JSONResponse(status_code=503, content={"detail":"Database is unavailable. Check DATABASE_URL, database availability, and migrations."})

def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(IntegrityError, handle_integrity_error)
    app.add_exception_handler(OperationalError, handle_database_unavailable)
