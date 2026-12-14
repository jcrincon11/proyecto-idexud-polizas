"""Usuario actual y parámetros del sistema."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, get_db, require_roles
from app.core.config import settings
from app.services import configuracion_service as config

router = APIRouter(tags=["Configuración"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


@router.get("/me", summary="Usuario autenticado")
async def yo(usuario: CurrentUser):
    return {
        "email": usuario.email, "nombre": usuario.nombre, "rol": usuario.rol,
        "roles": list(usuario.roles), "origen": usuario.origen,
        "funciones": {
            # Hay IA si algún proveedor de la cadena puede responder (Ollama no
            # necesita clave; si no está abierto, la petición lo informa).
            "ia": any((p == "gemini" and settings.GEMINI_API_KEY) or (p == "claude" and settings.ANTHROPIC_API_KEY)
                      or p == "ollama" for p in settings.ia_proveedores),
            "ia_proveedores": settings.ia_proveedores,
            "correo_real": settings.MAIL_ENABLED,
            "auth_mode": settings.AUTH_MODE,
        },
    }


@router.get("/configuracion", summary="Parámetros del sistema")
async def listar(db: DbSession):
    return await config.obtener_todo(db)


class Valor(BaseModel):
    valor: Any


def _validar(clave: str, valor: Any) -> Any:
    """Validación mínima por clave para no guardar algo que rompa el scheduler."""
    if clave == "umbrales_alerta":
        if not isinstance(valor, list) or not all(isinstance(v, int) and 0 <= v <= 365 for v in valor):
            raise ValueError("Debe ser una lista de días entre 0 y 365.")
        return sorted(set(valor), reverse=True)
    if clave in ("dias_por_vencer", "dias_alerta_cartera"):
        if not isinstance(valor, int) or not 0 <= valor <= 365:
            raise ValueError("Debe ser un número de días entre 0 y 365.")
    if clave in ("notificar_supervisor", "notificar_corredor", "resumen_semanal") and not isinstance(valor, bool):
        raise ValueError("Debe ser verdadero o falso.")
    if clave == "destinatarios":
        if not isinstance(valor, dict) or not all(
            isinstance(v, list) and all(isinstance(c, str) and "@" in c for c in v) for v in valor.values()
        ):
            raise ValueError("Cada grupo debe ser una lista de correos.")
    if clave == "pesos_riesgo":
        if not isinstance(valor, dict) or sum(valor.values()) <= 0:
            raise ValueError("Los pesos deben ser números positivos.")
    if clave == "requisitos_cobertura_defecto":
        if not isinstance(valor, list) or not all(
            {"tipo", "porcentaje_valor", "meses_posteriores"} <= set(r) for r in valor
        ):
            raise ValueError("Cada requisito necesita tipo, porcentaje_valor y meses_posteriores.")
    return valor


@router.put("/configuracion/{clave}", summary="Cambiar un parámetro", dependencies=[require_roles("ADMIN")])
async def guardar(clave: str, cuerpo: Valor, db: DbSession, usuario: CurrentUser):
    if clave not in config.DEFAULTS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Parámetro desconocido.")
    try:
        valor = _validar(clave, cuerpo.valor)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    await config.guardar(db, clave, valor, usuario.email)
    await db.commit()
    return {"clave": clave, "valor": valor}
