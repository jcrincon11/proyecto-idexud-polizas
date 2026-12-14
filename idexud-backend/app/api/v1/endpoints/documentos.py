"""Documentos adjuntos de las pólizas."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, get_db, require_roles
from app.models.documento import Documento, TipoDocumento
from app.models.poliza import Poliza
from app.services import documentos_service as docs

router = APIRouter(tags=["Documentos"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


class DocumentoSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    poliza_id: int
    tipo: TipoDocumento
    nombre_original: str
    content_type: str
    tamano_bytes: int
    sha256: str
    descripcion: str | None
    subido_por: str
    created_at: datetime


async def crear_documento(db: AsyncSession, poliza_id: int, archivo: UploadFile, tipo: TipoDocumento,
                          descripcion: str | None, usuario: str) -> Documento:
    contenido, content_type, extension = await docs.leer_y_validar(archivo)
    ruta, sha = await docs.guardar(poliza_id, contenido, extension)
    documento = Documento(
        poliza_id=poliza_id, tipo=tipo, nombre_original=(archivo.filename or f"documento{extension}")[:255],
        ruta=ruta, content_type=content_type, tamano_bytes=len(contenido), sha256=sha,
        descripcion=descripcion, subido_por=usuario,
    )
    db.add(documento)
    if tipo == TipoDocumento.POLIZA:
        poliza = await db.get(Poliza, poliza_id)
        poliza.ruta_documento = ruta
    await db.flush()
    return documento


@router.get("/polizas/{poliza_id}/documentos", response_model=list[DocumentoSalida])
async def listar(poliza_id: int, db: DbSession):
    return (await db.execute(
        select(Documento).where(Documento.poliza_id == poliza_id).order_by(Documento.created_at.desc())
    )).scalars().all()


@router.post("/polizas/{poliza_id}/documentos", response_model=DocumentoSalida,
             status_code=status.HTTP_201_CREATED,
             dependencies=[require_roles("PMO", "JURIDICA", "FINANCIERA")])
async def subir(
    poliza_id: int,
    db: DbSession,
    usuario: CurrentUser,
    archivo: UploadFile = File(...),
    tipo: TipoDocumento = Form(TipoDocumento.OTRO),
    descripcion: str | None = Form(None),
):
    if await db.get(Poliza, poliza_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Póliza no encontrada.")
    documento = await crear_documento(db, poliza_id, archivo, tipo, descripcion, usuario.email)
    await db.commit()
    await db.refresh(documento)
    return documento


@router.get("/documentos/{documento_id}/descargar", summary="Descargar o ver un documento")
async def descargar(documento_id: int, db: DbSession, inline: bool = False):
    documento = await db.get(Documento, documento_id)
    if documento is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Documento no encontrado.")
    ruta = docs.ruta_absoluta(documento.ruta)
    if not ruta.exists():
        raise HTTPException(status.HTTP_410_GONE, "El archivo ya no está en el servidor.")
    return FileResponse(
        ruta, media_type=documento.content_type, filename=documento.nombre_original,
        content_disposition_type="inline" if inline else "attachment",
    )


@router.delete("/documentos/{documento_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[require_roles("JURIDICA")])
async def eliminar(documento_id: int, db: DbSession):
    documento = await db.get(Documento, documento_id)
    if documento is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Documento no encontrado.")
    ruta = documento.ruta
    await db.delete(documento)
    await db.commit()
    await docs.eliminar_archivo(ruta)
