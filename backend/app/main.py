"""FastAPI application factory and router mounting."""
from fastapi import FastAPI
from fastapi.responses import FileResponse, RedirectResponse

from app.core.config import settings
from app.routers import admin, attendance, auth, geofence, me, web
from app.web import WEB_DIR


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Offline-first mobile attendance system — backend API.",
    )

    @app.get("/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    # Unified web app served at the root — one login, routes by role (admin vs employee).
    @app.get("/", include_in_schema=False)
    def web_root() -> FileResponse:
        return FileResponse(WEB_DIR / "app.html")

    # Legacy paths now point at the unified app (kept so old links/QRs still work).
    @app.get("/portal", include_in_schema=False)
    def web_portal() -> RedirectResponse:
        return RedirectResponse(url="/")

    @app.get("/checkin", include_in_schema=False)
    def web_checkin_redirect() -> RedirectResponse:
        return RedirectResponse(url="/")

    prefix = settings.api_v1_prefix
    app.include_router(auth.router, prefix=prefix)
    app.include_router(geofence.router, prefix=prefix)
    app.include_router(attendance.router, prefix=prefix)
    app.include_router(admin.router, prefix=prefix)
    app.include_router(me.router, prefix=prefix)
    # Web pages (/checkin) + server-info for the QR code. Router carries its own paths.
    app.include_router(web.router)

    return app


app = create_app()
