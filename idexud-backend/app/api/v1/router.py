"""app/api/v1/router.py — Router central de la API v1.

Todas las rutas incluidas aquí quedan detrás de get_current_user (ver main.py).
El portal público de corredores se registra aparte, en main.py.
"""
from fastapi import APIRouter

from app.core.config import settings
from app.api.v1.endpoints import (
    alertas,
    analitica,
    anexos,
    aseguradoras,
    auditoria,
    cartera,
    checklist,
    configuracion,
    contratistas,
    documentos,
    entidades,
    expediente,
    ia,
    polizas,
    portal,
    reportes,
    sincronizacion,
    siniestros,
    solicitudes,
)

api_router = APIRouter()

# Núcleo
api_router.include_router(polizas.router)
api_router.include_router(aseguradoras.router)
api_router.include_router(contratistas.router)
api_router.include_router(entidades.router, tags=["Entidades"])
api_router.include_router(checklist.router)
api_router.include_router(cartera.router)
api_router.include_router(anexos.router)
api_router.include_router(solicitudes.router)
api_router.include_router(sincronizacion.router)
api_router.include_router(reportes.router, prefix="/reportes")

# Módulos v2
api_router.include_router(alertas.router)
api_router.include_router(auditoria.router)
api_router.include_router(documentos.router)
api_router.include_router(siniestros.router)
api_router.include_router(configuracion.router)
api_router.include_router(analitica.router)
api_router.include_router(expediente.router)
api_router.include_router(ia.router)
api_router.include_router(portal.router_privado)

# Datos de demostración: solo en desarrollo Y con ENABLE_SEED=true (E-20)
if settings.is_development and settings.ENABLE_SEED:
    from app.api.v1.endpoints import seed

    api_router.include_router(seed.router)
