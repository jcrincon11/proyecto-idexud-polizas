"""app/api/v1/endpoints/contratistas.py — List + Create (para selects del form)."""
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated
from fastapi import Depends

from app.api.deps import get_db, require_roles
from app.models.contratista import Contratista
from app.schemas.contratista import ContratistaCreate, ContratistaResponse

router = APIRouter(prefix="/contratistas", tags=["Contratistas"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


@router.get("/", response_model=list[ContratistaResponse])
async def listar_contratistas(db: DbSession):
    result = await db.execute(
        select(Contratista).where(Contratista.activo.is_(True)).order_by(Contratista.nombre_razon_social)
    )
    return result.scalars().all()


@router.post("/", response_model=ContratistaResponse, status_code=status.HTTP_201_CREATED,
             dependencies=[require_roles("PMO", "JURIDICA")])
async def crear_contratista(payload: ContratistaCreate, db: DbSession):
    # El número de identificación es único: sin esta revisión el duplicado era un error 500.
    existe = (await db.execute(select(Contratista.id).where(
        Contratista.numero_identificacion == payload.numero_identificacion))).first()
    if existe:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            detail=f"Ya existe un contratista con identificación '{payload.numero_identificacion}'.")
    contratista = Contratista(**payload.model_dump())
    db.add(contratista)
    await db.commit()
    await db.refresh(contratista)
    return contratista
