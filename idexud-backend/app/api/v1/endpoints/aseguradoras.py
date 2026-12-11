"""
app/api/v1/endpoints/aseguradoras.py
======================================
POST /aseguradoras/ (crear) y PUT /aseguradoras/{id} (editar).

El listado enriquecido (con conteo de pólizas y búsqueda) y el borrado viven
en entidades.py → GET y DELETE /aseguradoras.
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_roles
from app.models.aseguradora import Aseguradora
from app.schemas.aseguradora import AseguradoraCreate, AseguradoraResponse

router = APIRouter(prefix="/aseguradoras", tags=["Aseguradoras"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


async def _validar_unicos(db: AsyncSession, nombre: str, nit: str, excluir_id: int | None = None) -> None:
    """Nombre y NIT son únicos en la tabla: sin esto el duplicado era un error 500."""
    for campo, valor, texto in ((Aseguradora.nombre, nombre, "el nombre"), (Aseguradora.nit, nit, "el NIT")):
        stmt = select(Aseguradora.id).where(campo == valor)
        if excluir_id is not None:
            stmt = stmt.where(Aseguradora.id != excluir_id)
        if (await db.execute(stmt)).first():
            raise HTTPException(status.HTTP_409_CONFLICT, detail=f"Ya existe una aseguradora con {texto} '{valor}'.")


@router.post("/", response_model=AseguradoraResponse, status_code=status.HTTP_201_CREATED,
             dependencies=[require_roles("JURIDICA")])
async def crear_aseguradora(payload: AseguradoraCreate, db: DbSession):
    await _validar_unicos(db, payload.nombre, payload.nit)
    aseguradora = Aseguradora(**payload.model_dump())
    db.add(aseguradora)
    await db.commit()
    await db.refresh(aseguradora)
    return aseguradora


@router.put("/{aseguradora_id}", response_model=AseguradoraResponse, dependencies=[require_roles("JURIDICA")])
async def editar_aseguradora(aseguradora_id: int, payload: AseguradoraCreate, db: DbSession):
    aseguradora = await db.get(Aseguradora, aseguradora_id)
    if not aseguradora:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Aseguradora no encontrada")
    await _validar_unicos(db, payload.nombre, payload.nit, excluir_id=aseguradora_id)
    for campo, valor in payload.model_dump().items():
        setattr(aseguradora, campo, valor)
    await db.commit()
    await db.refresh(aseguradora)
    return aseguradora
