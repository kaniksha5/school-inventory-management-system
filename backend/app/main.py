"""FastAPI application entry point.

The imported compatibility names below remain available for existing callers.
"""
from fastapi import FastAPI
from .api.routes import analytics, health, inventory, jobs, masters, procurement, reports, requests
from .api.routes.auth import router as auth_router
from .core.config import configure_middleware
from .core.errors import (
    handle_database_unavailable,
    handle_integrity_error,
    register_exception_handlers,
)
from .db import get_db
from .schemas.requests import RequestLineInput
from .services.records import require, serialize
from .services.stock_helpers import change_balance, move

app = FastAPI(title="School Inventory")
register_exception_handlers(app)
configure_middleware(app)

app.include_router(auth_router)
for route_module in (
    health,
    masters,
    inventory,
    requests,
    procurement,
    analytics,
    reports,
    jobs,
):
    app.include_router(route_module.router)
