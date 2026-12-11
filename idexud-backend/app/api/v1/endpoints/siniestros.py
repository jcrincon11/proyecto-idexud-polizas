"""
Siniestros: reclamaciones contra una póliza.

Flujo: REPORTADO → EN_INVESTIGACION → APROBADO → PAGADO
                                   ↘ NEGADO      ↘ CERRADO
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_db, require_roles
from app.models.poliza import Poliza
from app.models.siniestro import EstadoSiniestro, Siniestro

router = APIRouter(tags=["Siniestros"])
DbSession = Annotated[AsyncSession, Depends(get_db)]

TRANSICIONES = {
    EstadoSiniestro.REPORTADO: {EstadoSiniestro.EN_INVESTIGACION, EstadoSiniestro.CERRADO},
    EstadoSiniestro.EN_INVESTIGACION: {EstadoSiniestro.APROBADO, EstadoSiniestro.NEGADO, EstadoSiniestro.CERRADO},
    EstadoSiniestro.APROBADO: {EstadoSiniestro.PAGADO, EstadoSiniestro.CERRADO},
    EstadoSiniestro.NEGADO: {EstadoSiniestro.CERRADO, EstadoSiniestro.EN_INVESTIGACION},
    EstadoSiniestro.PAGADO: {EstadoSiniestro.CERRADO},
    EstadoSiniestro.CERRADO: set(),
}
FINALES = {EstadoSiniestro.PAGADO, EstadoSiniestro.NEGADO, EstadoSiniestro.CERRADO}


class SiniestroCrear(BaseModel):
    poliza_id: int = Field(gt=0)
    numero_radicado: str | None = Field(default=None, max_length=100)
    fecha_ocurrencia: date
    fecha_reporte: date
    descripcion: str = Field(min_length=5, max_length=5000)
    valor_reclamado: Decimal | None = Field(default=None, ge=0)
    observaciones: str | None = None


class SiniestroActualizar(BaseModel):
    estado: EstadoSiniestro | None = None
    numero_radicado: str | None = Field(default=None, max_length=100)
    valor_reclamado: Decimal | None = Field(default=None, ge=0)
    valor_reconocido: Decimal | None = Field(default=None, ge=0)
    fecha_resolucion: date | None = None
    observaciones: str | None = None


class SiniestroSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    poliza_id: int
    numero_poliza: str | None = None
    aseguradora: str | None = None
    numero_radicado: str | None
    fecha_ocurrencia: date
    fecha_reporte: date
    descripcion: str
    valor_reclamado: Decimal | None
    valor_reconocido: Decimal | None
    estado: EstadoSiniestro
    fecha_resolucion: date | None
    observaciones: str | None
    dias_abierto: int
    transiciones_permitidas: list[EstadoSiniestro]
    created_at: datetime


def _salida(s: Siniestro) -> SiniestroSalida:
    fin = s.fecha_resolucion or date.today()
    return SiniestroSalida(
        **{c: getattr(s, c) for c in (
            "id", "poliza_id", "numero_radicado", "fecha_ocurrencia", "fecha_reporte", "descripcion",
            "valor_reclamado", "valor_reconocido", "estado", "fecha_resolucion", "observaciones", "created_at")},
        numero_poliza=s.poliza.numero_poliza if s.poliza else None,
        aseguradora=s.poliza.aseguradora.nombre if s.poliza and s.poliza.aseguradora else None,
        dias_abierto=(fin - s.fecha_reporte).days,
        transiciones_permitidas=sorted(TRANSICIONES[s.estado], key=lambda e: e.value),
    )


def _consulta():
    return select(Siniestro).options(selectinload(Siniestro.poliza).selectinload(Poliza.aseguradora))


@router.get("/siniestros", summary="Listar siniestros")
async def listar(
    db: DbSession,
    estado: EstadoSiniestro | None = None,
    poliza_id: int | None = None,
    abiertos: bool | None = None,
    pagina: Annotated[int, Query(ge=1)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=100)] = 20,
):
    filtros = []
    if estado:
        filtros.append(Siniestro.estado == estado)
    if poliza_id:
        filtros.append(Siniestro.poliza_id == poliza_id)
    if abiertos is True:
        filtros.append(Siniestro.estado.not_in(FINALES))
    total = (await db.execute(select(func.count()).select_from(Siniestro).where(*filtros))).scalar_one()
    filas = (await db.execute(
        _consulta().where(*filtros).order_by(Siniestro.fecha_reporte.desc())
        .offset((pagina - 1) * por_pagina).limit(por_pagina)
    )).scalars().all()
    resumen = dict((await db.execute(select(Siniestro.estado, func.count()).group_by(Siniestro.estado))).all())
    reclamado = (await db.execute(select(func.coalesce(func.sum(Siniestro.valor_reclamado), 0)))).scalar_one()
    reconocido = (await db.execute(select(func.coalesce(func.sum(Siniestro.valor_reconocido), 0)))).scalar_one()
    return {
        "total": total, "items": [_salida(s) for s in filas],
        "resumen": {
            "por_estado": {k.value: v for k, v in resumen.items()},
            "valor_reclamado": float(reclamado), "valor_reconocido": float(reconocido),
        },
    }


@router.post("/siniestros", status_code=status.HTTP_201_CREATED, response_model=SiniestroSalida,
             dependencies=[require_roles("JURIDICA")])
async def crear(datos: SiniestroCrear, db: DbSession):
    if await db.get(Poliza, datos.poliza_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Póliza no encontrada.")
    if datos.fecha_reporte < datos.fecha_ocurrencia:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            "La fecha de reporte no puede ser anterior a la de ocurrencia.")
    siniestro = Siniestro(**datos.model_dump(), estado=EstadoSiniestro.REPORTADO)
    db.add(siniestro)
    await db.commit()
    return _salida((await db.execute(_consulta().where(Siniestro.id == siniestro.id))).scalar_one())


@router.patch("/siniestros/{siniestro_id}", response_model=SiniestroSalida,
              dependencies=[require_roles("JURIDICA")])
async def actualizar(siniestro_id: int, datos: SiniestroActualizar, db: DbSession):
    s = (await db.execute(_consulta().where(Siniestro.id == siniestro_id))).scalar_one_or_none()
    if s is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Siniestro no encontrado.")
    cambios = datos.model_dump(exclude_unset=True)
    nuevo = cambios.pop("estado", None)
    if nuevo and nuevo != s.estado:
        if nuevo not in TRANSICIONES[s.estado]:
            raise HTTPException(status.HTTP_409_CONFLICT,
                                f"No se puede pasar de {s.estado.value} a {nuevo.value}.")
        if nuevo == EstadoSiniestro.PAGADO and not (cambios.get("valor_reconocido") or s.valor_reconocido):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                                "Para marcar PAGADO registre el valor reconocido.")
        s.estado = nuevo
        if nuevo in FINALES and not (cambios.get("fecha_resolucion") or s.fecha_resolucion):
            s.fecha_resolucion = date.today()
    for campo, valor in cambios.items():
        setattr(s, campo, valor)
    await db.commit()
    return _salida(s)
