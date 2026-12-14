"""
app/api/v1/endpoints/anexos.py
================================
Endpoints para gestionar los anexos (prórrogas / adiciones de dinero) de una póliza.

  GET  /polizas/{poliza_id}/anexos
      → Lista los anexos de la póliza, más reciente primero.

  POST /polizas/{poliza_id}/anexos
      → Crea un nuevo anexo asociado a la póliza.
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, get_db, require_roles
from app.models.anexo import Anexo
from app.models.poliza import EstadoPoliza, Poliza
from app.schemas.anexo import AnexoCreate, AnexoResponse

router = APIRouter(tags=["Anexos"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


async def _get_poliza_o_404(poliza_id: int, db: AsyncSession) -> Poliza:
    poliza = (await db.execute(
        select(Poliza).where(Poliza.id == poliza_id)
    )).scalar_one_or_none()
    if poliza is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Póliza con ID {poliza_id} no encontrada.",
        )
    return poliza


@router.get(
    "/polizas/{poliza_id}/anexos",
    response_model=list[AnexoResponse],
    summary="Listar anexos de una póliza",
)
async def listar_anexos(poliza_id: int, db: DbSession) -> list[AnexoResponse]:
    await _get_poliza_o_404(poliza_id, db)

    anexos = (await db.execute(
        select(Anexo)
        .where(Anexo.poliza_id == poliza_id)
        .order_by(Anexo.created_at.desc())
    )).scalars().all()

    return [AnexoResponse.model_validate(a) for a in anexos]


@router.post(
    "/polizas/{poliza_id}/anexos",
    response_model=AnexoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear un anexo para una póliza",
    dependencies=[require_roles("JURIDICA")],
)
async def crear_anexo(
    poliza_id: int,
    payload: AnexoCreate,
    db: DbSession,
    current_user: CurrentUser,
) -> AnexoResponse:
    poliza = await _get_poliza_o_404(poliza_id, db)

    anexo = Anexo(poliza_id=poliza_id, **payload.model_dump())
    db.add(anexo)

    # El anexo modifica la póliza: prórroga → nueva vigencia; adición → más valor.
    if anexo.nueva_fecha_fin and anexo.nueva_fecha_fin > poliza.vigencia_hasta:
        poliza.vigencia_hasta = anexo.nueva_fecha_fin
        if poliza.estado in (EstadoPoliza.POR_VENCER, EstadoPoliza.VENCIDA):
            poliza.estado = EstadoPoliza.ACTIVA  # el scheduler lo recalcula a diario
    if anexo.valor_adicionado:
        poliza.valor_asegurado = (poliza.valor_asegurado or 0) + anexo.valor_adicionado
    poliza.modificado_por = current_user.email
    await db.commit()
    await db.refresh(anexo)
    return AnexoResponse.model_validate(anexo)
