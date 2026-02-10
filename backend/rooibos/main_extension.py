from fastapi import FastAPI
from starlette.middleware.base import BaseHTTPMiddleware
from rooibos.routers import drives
from rooibos.config_extension import init_extended_config
from rooibos.routers import (
    corpsearch,
    mycompanies,
    folders,
    rooibosfiles,
    auth,
    payments,
)


class CustomHeaderMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers["X-Custom-Header"] = "Custom Value"
        return response


def extend_app(app: FastAPI):
    """
    Extend the FastAPI application with additional configurations and middlewares

    Args:
        app (FastAPI): The main FastAPI application instance
    """

    app.include_router(
        corpsearch.router, prefix="/api/v1/rooibos/corpsearch", tags=["corpsearch"]
    )
    app.include_router(
        mycompanies.router, prefix="/api/v1/rooibos/mycompanies", tags=["mycompanies"]
    )
    app.include_router(
        folders.router, prefix="/api/v1/rooibos/folders", tags=["folders"]
    )
    app.include_router(
        rooibosfiles.router,
        prefix="/api/v1/rooibos/rooibosfiles",
        tags=["rooibosfiles"],
    )
    app.include_router(auth.router, prefix="/api/v1/rooibos/auth", tags=["auth"])
    app.include_router(
        payments.router, prefix="/api/v1/rooibos/payments", tags=["payments"]
    )
    app.include_router(drives.router, prefix="/api/v1/rooibos/drive", tags=["drive"])

    init_extended_config(app)

    @app.get("/api/naver-map-key")
    async def get_naver_map_key():
        return {"api_key": app.state.config.NAVER_MAP_API_KEY}

    @app.get("/api/v1/rooibos/config")
    async def get_config():
        return {
            "ENABLE_CONTENT_DRIVE": app.state.config.ENABLE_CONTENT_DRIVE,
            "ENABLE_COMPANY_SEARCH": app.state.config.ENABLE_COMPANY_SEARCH,
        }

    return app
