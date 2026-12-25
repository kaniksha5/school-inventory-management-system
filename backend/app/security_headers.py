import os

from starlette.types import ASGIApp, Message, Receive, Scope, Send


_SECURITY_HEADERS = {
    b"x-content-type-options": b"nosniff",
    b"x-frame-options": b"DENY",
    b"referrer-policy": b"strict-origin-when-cross-origin",
    b"permissions-policy": b"camera=(), microphone=(), geolocation=()",
}
_CONTENT_SECURITY_POLICY = (
    b"default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; object-src 'none'"
)
_DOCUMENTATION_PATHS = ("/docs", "/redoc")


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        is_documentation = any(path == prefix or path.startswith(prefix + "/") for prefix in _DOCUMENTATION_PATHS)

        async def send_with_security_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = [
                    (name, value)
                    for name, value in message.get("headers", [])
                    if name.lower() not in _SECURITY_HEADERS
                    and name.lower() not in {b"content-security-policy", b"strict-transport-security"}
                ]
                headers.extend(_SECURITY_HEADERS.items())
                if not is_documentation:
                    headers.append((b"content-security-policy", _CONTENT_SECURITY_POLICY))
                if (
                    os.environ.get("ENVIRONMENT", "").strip().lower() in {"production", "prod"}
                    and scope.get("scheme") == "https"
                ):
                    headers.append((b"strict-transport-security", b"max-age=31536000"))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_security_headers)
