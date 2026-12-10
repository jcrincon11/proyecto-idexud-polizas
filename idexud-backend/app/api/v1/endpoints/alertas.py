"""Alertas (bandeja de notificaciones) y control del scheduler."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUser, get_db, require_roles
from app.models.alerta import AlertaVencimiento, CanalAlerta, EstadoAlerta, TipoAlerta
from app.models.poliza import Poliza
from app.tasks import alertas_scheduler as scheduler

router = APIRouter(tags=["Alertas"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


class AlertaSalida(BaseModel):
    id: int
    poliza_id: int
    numero_poliza: str | None
    contratista: str | None
    tipo: TipoAlerta
    canal: CanalAlerta
    destinatario: str
    asunto: str | None
    dias_restantes: int
    estado: EstadoAlerta
    mensaje_error: str | None
    leida: bool
    enviada_at: datetime | None
    created_at: datetime


class AlertaActualizar(BaseModel):
    leida: bool | None = None
    ignorar: bool | None = None


def _salida(a: AlertaVencimiento) -> AlertaSalida:
    p = a.poliza
    return AlertaSalida(
        id=a.id, poliza_id=a.poliza_id, numero_poliza=p.numero_poliza if p else None,
        contratista=p.contratista.nombre_razon_social if p and p.contratista else None,
        tipo=a.tipo, canal=a.canal, destinatario=a.destinatario, asunto=a.asunto,
        dias_restantes=a.dias_restantes, estado=a.estado, mensaje_error=a.mensaje_error,
        leida=a.leida, enviada_at=a.enviada_at, created_at=a.created_at,
    )


@router.get("/alertas", summary="Listar alertas")
async def listar_alertas(
    db: DbSession,
    canal: CanalAlerta | None = None,
    tipo: TipoAlerta | None = None,
    estado: EstadoAlerta | None = None,
    leida: bool | None = None,
    poliza_id: int | None = None,
    pagina: Annotated[int, Query(ge=1)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=200)] = 50,
):
    filtros = []
    if canal:
        filtros.append(AlertaVencimiento.canal == canal)
    if tipo:
        filtros.append(AlertaVencimiento.tipo == tipo)
    if estado:
        filtros.append(AlertaVencimiento.estado == estado)
    if leida is not None:
        filtros.append(AlertaVencimiento.leida.is_(leida))
    if poliza_id:
        filtros.append(AlertaVencimiento.poliza_id == poliza_id)
    total = (await db.execute(select(func.count()).select_from(AlertaVencimiento).where(*filtros))).scalar_one()
    filas = (await db.execute(
        select(AlertaVencimiento)
        .options(selectinload(AlertaVencimiento.poliza).selectinload(Poliza.contratista))
        .where(*filtros)
        .order_by(AlertaVencimiento.created_at.desc(), AlertaVencimiento.id.desc())
        .offset((pagina - 1) * por_pagina).limit(por_pagina)
    )).scalars().all()
    return {"total": total, "pagina": pagina, "por_pagina": por_pagina, "items": [_salida(a) for a in filas]}


@router.get("/alertas/stats", summary="Estadísticas de alertas")
async def estadisticas(db: DbSession):
    por_estado = dict((await db.execute(
        select(AlertaVencimiento.estado, func.count()).group_by(AlertaVencimiento.estado)
    )).all())
    por_tipo = dict((await db.execute(
        select(AlertaVencimiento.tipo, func.count())
        .where(AlertaVencimiento.canal == CanalAlerta.SISTEMA).group_by(AlertaVencimiento.tipo)
    )).all())
    correos = dict((await db.execute(
        select(AlertaVencimiento.estado, func.count())
        .where(AlertaVencimiento.canal == CanalAlerta.EMAIL).group_by(AlertaVencimiento.estado)
    )).all())
    no_leidas = (await db.execute(
        select(func.count()).select_from(AlertaVencimiento).where(
            AlertaVencimiento.canal == CanalAlerta.SISTEMA, AlertaVencimiento.leida.is_(False))
    )).scalar_one()
    return {
        "no_leidas": no_leidas,
        "por_estado": {k.value: v for k, v in por_estado.items()},
        "por_tipo": {k.value: v for k, v in por_tipo.items()},
        "correos": {k.value: v for k, v in correos.items()},
    }


@router.patch("/alertas/{alerta_id}", summary="Marcar como leída o ignorar")
async def actualizar_alerta(alerta_id: int, cambios: AlertaActualizar, db: DbSession):
    alerta = (await db.execute(
        select(AlertaVencimiento)
        .options(selectinload(AlertaVencimiento.poliza).selectinload(Poliza.contratista))
        .where(AlertaVencimiento.id == alerta_id)
    )).scalar_one_or_none()
    if alerta is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alerta no encontrada.")
    if cambios.leida is not None:
        alerta.leida = cambios.leida
    if cambios.ignorar:
        alerta.estado = EstadoAlerta.IGNORADA
        alerta.leida = True
    await db.commit()
    return _salida(alerta)


@router.post("/alertas/marcar-leidas", summary="Marcar todas las alertas internas como leídas")
async def marcar_todas(db: DbSession):
    resultado = await db.execute(
        update(AlertaVencimiento)
        .where(AlertaVencimiento.canal == CanalAlerta.SISTEMA, AlertaVencimiento.leida.is_(False))
        .values(leida=True)
    )
    await db.commit()
    return {"actualizadas": resultado.rowcount}


# ── Scheduler ────────────────────────────────────────────────────────────────

@router.get("/admin/scheduler", summary="Estado del programador de tareas")
async def estado(_: CurrentUser):
    return scheduler.estado_scheduler()


@router.post("/admin/scheduler/{tarea}/ejecutar", summary="Ejecutar una tarea ahora",
             dependencies=[require_roles("ADMIN")])
async def ejecutar(tarea: str):
    try:
        return {"tarea": tarea, "resultado": await scheduler.ejecutar_ahora(tarea)}
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND,
                            f"Tarea desconocida. Opciones: {', '.join(scheduler.JOBS)}")
