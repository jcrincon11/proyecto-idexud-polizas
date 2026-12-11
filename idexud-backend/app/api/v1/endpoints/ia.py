"""
POST /polizas/extraer-pdf — lectura automática del PDF con IA (N-07).

Devuelve una propuesta para el formulario de la póliza; no guarda nada.
Cada campo trae la evidencia (fragmento literal del PDF) para revisarlo.
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, get_db, require_roles
from app.models.aseguradora import Aseguradora
from app.models.contratista import Contratista
from app.services import documentos_service as docs
from app.services import asistente_service
from app.services import ia_proveedores
from app.services import ia_service as ia
from app.services.auditoria_service import registrar_evento

router = APIRouter(tags=["Inteligencia artificial"])
logger = logging.getLogger("idexud.ia")
DbSession = Annotated[AsyncSession, Depends(get_db)]


@router.post("/polizas/extraer-pdf", summary="Leer el PDF de una póliza con IA",
             dependencies=[require_roles("PMO", "JURIDICA")])
async def extraer_pdf(db: DbSession, usuario: CurrentUser, archivo: UploadFile = File(...)):
    contenido, content_type, _ = await docs.leer_y_validar(archivo)
    try:
        resultado = await ia.extraer_poliza(contenido, content_type)
    except ia.IANoDisponible as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc))
    except ia.IARechazo as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))

    d = resultado.datos
    aseguradoras = [(a.id, a.nombre, a.nit) for a in (await db.execute(select(Aseguradora))).scalars()]
    contratistas = [(c.id, c.nombre_razon_social, c.numero_identificacion)
                    for c in (await db.execute(select(Contratista))).scalars()]
    aseguradora_id = ia.mejor_coincidencia(d["aseguradora"]["valor"], d["aseguradora_nit"]["valor"], aseguradoras)
    contratista_id = ia.mejor_coincidencia(d["tomador"]["valor"], d["tomador_nit"]["valor"], contratistas)

    registrar_evento(
        db.sync_session, accion="LECTURA_IA", entidad="poliza",
        descripcion=f"PDF «{(archivo.filename or 'documento')[:120]}» leído con IA ({resultado.modelo})",
    )
    await db.commit()
    logger.info("Lectura IA por %s: %d tokens entrada / %d salida",
                usuario.email, resultado.tokens_entrada, resultado.tokens_salida)
    return {
        "campos": {k: v for k, v in d.items() if isinstance(v, dict)},
        "amparos": d.get("amparos", []),
        "es_poliza": d.get("es_poliza", True),
        "observaciones": d.get("observaciones", ""),
        "sugerencias": {"aseguradora_id": aseguradora_id, "contratista_id": contratista_id},
        "modelo": resultado.modelo,
    }


@router.get("/ia/estado", summary="Proveedores de IA configurados")
async def estado_ia():
    return await ia_proveedores.estado()


class Pregunta(BaseModel):
    pregunta: str = Field(min_length=3, max_length=500)


@router.post("/asistente", summary="Preguntar sobre las pólizas en lenguaje natural (X-04)")
async def asistente(datos: Pregunta, db: DbSession, usuario: CurrentUser):
    """Solo lectura: la IA arma un plan de búsqueda y el servidor lo ejecuta."""
    try:
        r = await asistente_service.preguntar(db, datos.pregunta.strip())
    except ia.IANoDisponible as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc))
    except ia.IARechazo as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    registrar_evento(db.sync_session, accion="CONSULTA_IA", entidad="poliza",
                     descripcion=f"Asistente ({r['modelo']}): «{datos.pregunta[:150]}»")
    await db.commit()
    logger.info("Asistente por %s: %s", usuario.email, r["plan"])
    return r
