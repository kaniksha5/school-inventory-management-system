from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from ..security import allow_private_network, allowed_origins
from ..security_headers import SecurityHeadersMiddleware

def configure_middleware(app: FastAPI) -> None:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=sorted(allowed_origins()),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
        allow_private_network=allow_private_network(),
    )
    app.add_middleware(SecurityHeadersMiddleware)
