"""
Portal del corredor.

Un usuario de IDEXUD genera un enlace para una póliza; el corredor lo recibe por
correo y sube la póliza renovada (o el anexo) SIN tener cuenta en el sistema.

Seguridad:
  - El token es aleatorio (256 bits) y en BD solo se guarda su SHA-256.
  - Expira (por defecto 7 días) y es de un solo uso.
  - El portal solo muestra lo mínimo de la póliza (número, tipo, vencimiento).
"""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUser, get_db, require_roles
from app.api.v1.endpoints.documentos import crear_documento
from app.core.config import settings
from app.core.contexto import usuario_actual
from app.models.alerta import AlertaVencimiento, CanalAlerta, EstadoAlerta, TipoAlerta
from app.models.documento import TipoDocumento
from app.models.poliza import EstadoPoliza, Poliza
from app.models.portal import EnlaceCorredor
from app.services.correo import enviar_correo, plantilla, tabla

# Rutas públicas (sin login): se montan aparte en main.py
router = APIRouter(prefix="/portal", tags=["Portal corredor (público)"])
# Rutas internas (con login): se incluyen en el router principal
router_privado = APIRouter(tags=["Portal corredor"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class EnlaceCrear(BaseModel):
    dias_vigencia: int = Field(default=7, ge=1, le=30)
    mensaje: str | None = Field(default=None, max_length=1000)
    enviar_correo: bool = True


@router_privado.post("/polizas/{poliza_id}/enlace-corredor", status_code=status.HTTP_201_CREATED,
                     dependencies=[require_roles("PMO", "JURIDICA")])
async def crear_enlace(poliza_id: int, datos: EnlaceCrear, db: DbSession, usuario: CurrentUser):
    p = (await db.execute(select(Poliza).options(selectinload(Poliza.corredor)).where(Poliza.id == poliza_id))).scalar_one_or_none()
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Póliza no encontrada.")
    token = secrets.token_urlsafe(32)
    expira = datetime.now(timezone.utc) + timedelta(days=datos.dias_vigencia)
    db.add(EnlaceCorredor(token_hash=_hash(token), poliza_id=p.id, corredor_id=p.corredor_id,
                          mensaje=datos.mensaje, creado_por=usuario.email, expira_at=expira))
    url = f"{settings.FRONTEND_URL.rstrip('/')}/portal/{token}"

    envio = None
    if datos.enviar_correo and p.corredor and p.corredor.email_principal:
        cuerpo = plantilla(
            "Solicitud de documento de póliza",
            f"<p>Hola {p.corredor.nombre_corredor},</p>"
            f"<p>IDEXUD le solicita cargar el documento actualizado de esta póliza:</p>"
            + tabla([("Póliza", p.numero_poliza), ("Tipo", p.tipo.value),
                     ("Vence", p.vigencia_hasta.strftime("%d/%m/%Y"))])
            + (f"<p><i>{datos.mensaje}</i></p>" if datos.mensaje else "")
            + f"<p>El enlace es personal, de un solo uso y vence el {expira:%d/%m/%Y}.</p>",
            "Cargar documento", url,
        )
        resultado = await enviar_correo([p.corredor.email_principal], f"IDEXUD — cargar póliza {p.numero_poliza}", cuerpo)
        envio = resultado.detalle
    await db.commit()
    return {"url": url, "expira": expira.isoformat(), "correo": envio}


async def _enlace_valido(db: AsyncSession, token: str) -> EnlaceCorredor:
    enlace = (await db.execute(select(EnlaceCorredor).where(EnlaceCorredor.token_hash == _hash(token)))).scalar_one_or_none()
    if enlace is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "El enlace no existe.")
    if enlace.usado_at is not None:
        raise HTTPException(status.HTTP_410_GONE, "Este enlace ya fue utilizado.")
    if enlace.expira_at < datetime.now(timezone.utc):
        raise HTTPException(status.HTTP_410_GONE, "Este enlace expiró. Solicite uno nuevo a IDEXUD.")
    return enlace


@router.get("/{token}", summary="Información mínima para el corredor")
async def ver(token: str, db: DbSession):
    enlace = await _enlace_valido(db, token)
    p = await db.get(Poliza, enlace.poliza_id)
    return {"numero_poliza": p.numero_poliza, "tipo": p.tipo.value,
            "vigencia_hasta": p.vigencia_hasta.isoformat(), "mensaje": enlace.mensaje,
            "expira": enlace.expira_at.isoformat(), "max_mb": settings.MAX_UPLOAD_SIZE_MB}


@router.post("/{token}/documento", summary="El corredor sube el documento")
async def subir(token: str, db: DbSession, archivo: UploadFile = File(...)):
    enlace = await _enlace_valido(db, token)
    usuario_actual.set(f"corredor:{enlace.corredor_id or 'externo'}")
    documento = await crear_documento(db, enlace.poliza_id, archivo, TipoDocumento.POLIZA,
                                      "Cargado por el corredor desde el portal", f"corredor (enlace #{enlace.id})")
    enlace.usado_at = datetime.now(timezone.utc)
    enlace.documento_id = documento.id
    poliza = await db.get(Poliza, enlace.poliza_id)
    if poliza.estado == EstadoPoliza.BORRADOR:
        poliza.estado = EstadoPoliza.PENDIENTE_REVISION
    # Aviso interno para Jurídica
    ahora = datetime.now(timezone.utc)
    db.add(AlertaVencimiento(
        poliza_id=poliza.id, tipo=TipoAlerta.DOCUMENTO, dias_restantes=enlace.id,
        canal=CanalAlerta.SISTEMA, destinatario="bandeja", estado=EstadoAlerta.ENVIADA,
        asunto=f"El corredor cargó un documento para la póliza {poliza.numero_poliza}",
        programada_para=ahora, enviada_at=ahora, leida=False,
    ))
    await db.commit()
    return {"ok": True, "mensaje": "Documento recibido. IDEXUD lo revisará. Gracias.", "sha256": documento.sha256}
