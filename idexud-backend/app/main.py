import logging
import sys
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.deps import get_current_user
from app.api.v1.endpoints import portal
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import configurar_logging

# Forzar UTF-8 en stdout/stderr (tildes y ñ en la consola de Windows)
# reconfigure() cambia la codificación sin reemplazar el stream (no rompe pytest ni uvicorn).
if sys.platform == "win32":
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")

configurar_logging()
logger = logging.getLogger("idexud.main")

from app.services.auditoria_service import activar_auditoria  # noqa: E402

activar_auditoria()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Iniciando %s v%s (ambiente=%s, auth=%s)",
                settings.PROJECT_NAME, settings.PROJECT_VERSION,
                settings.AMBIENTE, settings.AUTH_MODE)
    # El esquema lo gestiona Alembic ("alembic upgrade head"); aquí no se crean tablas.
    from app.tasks.alertas_scheduler import iniciar_scheduler, detener_scheduler

    if settings.SCHEDULER_ENABLED:
        iniciar_scheduler()
    yield
    detener_scheduler()
    from app.db.session import engine

    await engine.dispose()
    logger.info("Aplicación detenida.")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.PROJECT_VERSION,
    lifespan=lifespan,
    description="Sistema de Gestión de Pólizas y Cartera — IDEXUD, Universidad Distrital",
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key", "X-Dev-Rol"],
    expose_headers=["Content-Disposition"],
)


@app.middleware("http")
async def cabeceras_seguridad(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


@app.exception_handler(RequestValidationError)
async def validation_handler(request, exc):
    errores = [
        {"campo": "→".join(str(parte) for parte in e["loc"][1:]), "mensaje": e["msg"]}
        for e in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": "Errores de validación", "errores": errores})


# Todas las rutas de la API exigen usuario autenticado...
app.include_router(
    api_router, prefix=settings.API_V1_PREFIX, dependencies=[Depends(get_current_user)]
)
# ...excepto el portal de corredores, que se protege con enlaces firmados.
app.include_router(portal.router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["Sistema"])
async def health_check():
    from sqlalchemy import text

    from app.db.session import engine
    from app.tasks.alertas_scheduler import estado_scheduler

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        bd = "ok"
    except Exception:
        bd = "error"
    sched = estado_scheduler()
    return {
        "status": "ok" if bd == "ok" else "degradado",
        "version": settings.PROJECT_VERSION,
        "base_de_datos": bd,
        "scheduler": "activo" if sched["activo"] else "inactivo",
        "modo_demo": settings.MODO_DEMO,
    }
