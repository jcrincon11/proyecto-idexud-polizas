"""Bitácora de auditoría e historial (línea de tiempo) de cada póliza."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_roles
from app.models.alerta import AlertaVencimiento, CanalAlerta
from app.models.auditoria import Auditoria
from app.models.documento import Documento

router = APIRouter(tags=["Auditoría"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


def _evento(a: Auditoria) -> dict:
    return {
        "id": a.id, "fecha": a.created_at.isoformat(), "usuario": a.usuario, "accion": a.accion,
        "entidad": a.entidad, "entidad_id": a.entidad_id, "poliza_id": a.poliza_id,
        "descripcion": a.descripcion, "cambios": a.cambios, "ip": a.ip,
    }


@router.get("/auditoria", summary="Consultar la bitácora", dependencies=[require_roles("ADMIN", "JURIDICA")])
async def consultar(
    db: DbSession,
    usuario: str | None = None,
    entidad: str | None = None,
    accion: str | None = None,
    poliza_id: int | None = None,
    desde: datetime | None = None,
    hasta: datetime | None = None,
    pagina: Annotated[int, Query(ge=1)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=200)] = 50,
):
    filtros = []
    if usuario:
        filtros.append(Auditoria.usuario.ilike(f"%{usuario}%"))
    if entidad:
        filtros.append(Auditoria.entidad == entidad)
    if accion:
        filtros.append(Auditoria.accion == accion)
    if poliza_id:
        filtros.append(Auditoria.poliza_id == poliza_id)
    if desde:
        filtros.append(Auditoria.created_at >= desde)
    if hasta:
        filtros.append(Auditoria.created_at <= hasta)
    total = (await db.execute(select(func.count()).select_from(Auditoria).where(*filtros))).scalar_one()
    filas = (await db.execute(
        select(Auditoria).where(*filtros).order_by(Auditoria.created_at.desc(), Auditoria.id.desc())
        .offset((pagina - 1) * por_pagina).limit(por_pagina)
    )).scalars().all()
    return {"total": total, "items": [_evento(a) for a in filas]}


async def linea_de_tiempo(db: AsyncSession, poliza_id: int) -> list[dict]:
    eventos = [
        {**_evento(a), "origen": "auditoria"}
        for a in (await db.execute(select(Auditoria).where(Auditoria.poliza_id == poliza_id))).scalars()
    ]
    for al in (await db.execute(
        select(AlertaVencimiento).where(AlertaVencimiento.poliza_id == poliza_id)
    )).scalars():
        if al.canal == CanalAlerta.SISTEMA:
            continue  # la alerta interna duplica a los correos; se muestra el envío real
        eventos.append({
            "id": f"alerta-{al.id}", "fecha": (al.enviada_at or al.created_at).isoformat(),
            "usuario": "sistema", "accion": f"ALERTA_{al.estado.value}", "entidad": "alerta",
            "descripcion": f"{al.asunto or 'Alerta'} → {al.destinatario}"
                           + (f" ({al.mensaje_error})" if al.mensaje_error else ""),
            "origen": "alerta",
        })
    # Documentos subidos antes de que existiera la auditoría
    auditados = {e.get("entidad_id") for e in eventos if e.get("entidad") == "documento"}
    for d in (await db.execute(select(Documento).where(Documento.poliza_id == poliza_id))).scalars():
        if d.id not in auditados:
            eventos.append({
                "id": f"doc-{d.id}", "fecha": d.created_at.isoformat(), "usuario": d.subido_por,
                "accion": "SUBIR_DOCUMENTO", "entidad": "documento",
                "descripcion": f"{d.tipo.value}: {d.nombre_original}", "origen": "documento",
            })
    eventos.sort(key=lambda e: e["fecha"], reverse=True)
    return eventos


@router.get("/polizas/{poliza_id}/historial", summary="Línea de tiempo de la póliza")
async def historial(poliza_id: int, db: DbSession):
    return await linea_de_tiempo(db, poliza_id)
