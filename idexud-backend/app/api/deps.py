"""
app/api/deps.py
===============
Dependencias inyectables de FastAPI: sesión de BD, usuario autenticado y roles.

Orden de autenticación de get_current_user:
  1. Authorization: Bearer <JWT de Keycloak>  → se valida firma (JWKS del realm),
     emisor, expiración y audiencia; los roles salen del token.
  2. X-API-Key                                → integraciones máquina a máquina
     (rol ADMIN, usuario "integracion"). Solo si API_KEY está configurada.
  3. AUTH_MODE=dev                            → usuario de desarrollo; el rol se
     toma del header X-Dev-Rol (lo envía el selector de rol de la demo).
  Si ninguno aplica → 401.
"""

import logging
import secrets
from collections.abc import AsyncGenerator
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.contexto import ip_actual, usuario_actual
from app.db.session import AsyncSessionLocal

logger = logging.getLogger("idexud.auth")

ROLES_VALIDOS = ("ADMIN", "PMO", "JURIDICA", "FINANCIERA")


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Sesión de BD por request; rollback ante error, cierre garantizado."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


@dataclass(frozen=True)
class Usuario:
    email: str
    nombre: str
    roles: tuple[str, ...]
    origen: str  # keycloak | api_key | dev

    @property
    def rol(self) -> str:
        """Rol principal (el de más privilegio)."""
        for r in ROLES_VALIDOS:
            if r in self.roles:
                return r
        return "LECTOR"

    def tiene_rol(self, *roles: str) -> bool:
        return "ADMIN" in self.roles or any(r in self.roles for r in roles)

    # Compatibilidad con el código existente que usa current_user["email"]
    def __getitem__(self, clave: str):
        return getattr(self, clave)


def _no_autorizado(detalle: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detalle,
        headers={"WWW-Authenticate": "Bearer"},
    )


@lru_cache(maxsize=1)
def _jwks_client() -> jwt.PyJWKClient:
    return jwt.PyJWKClient(
        f"{settings.keycloak_issuer}/protocol/openid-connect/certs", cache_keys=True
    )


def _roles_desde_token(payload: dict) -> tuple[str, ...]:
    crudos: set[str] = set(payload.get("realm_access", {}).get("roles", []))
    cliente = payload.get("resource_access", {}).get(settings.KEYCLOAK_CLIENT_ID, {})
    crudos.update(cliente.get("roles", []))
    mapa = settings.keycloak_role_map
    roles = {mapa[r] for r in crudos if r in mapa}
    roles.update(r for r in crudos if r in ROLES_VALIDOS)
    return tuple(sorted(roles))


def validar_jwt(token: str) -> Usuario:
    if not settings.KEYCLOAK_URL or not settings.KEYCLOAK_REALM:
        raise _no_autorizado("El servidor no tiene Keycloak configurado.")
    try:
        clave = _jwks_client().get_signing_key_from_jwt(token).key
        payload = jwt.decode(
            token,
            clave,
            algorithms=["RS256"],
            issuer=settings.keycloak_issuer,
            options={"verify_aud": False, "require": ["exp", "iss"]},
        )
    except jwt.ExpiredSignatureError:
        raise _no_autorizado("La sesión expiró. Inicie sesión nuevamente.")
    except jwt.PyJWTError as exc:
        logger.warning("JWT rechazado: %s", type(exc).__name__)
        raise _no_autorizado("Token de acceso inválido.")

    # Keycloak pone el cliente en 'azp' y no siempre en 'aud'.
    cliente = settings.KEYCLOAK_CLIENT_ID
    aud = payload.get("aud") or []
    aud = [aud] if isinstance(aud, str) else aud
    if cliente and payload.get("azp") != cliente and cliente not in aud:
        raise _no_autorizado("El token no fue emitido para esta aplicación.")

    return Usuario(
        email=payload.get("email") or payload.get("preferred_username") or payload["sub"],
        nombre=payload.get("name") or payload.get("preferred_username") or "Usuario",
        roles=_roles_desde_token(payload),
        origen="keycloak",
    )


async def get_current_user(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
    x_dev_rol: Annotated[str | None, Header(alias="X-Dev-Rol")] = None,
) -> Usuario:
    if authorization and authorization.lower().startswith("bearer "):
        usuario = validar_jwt(authorization[7:].strip())
    elif x_api_key and settings.API_KEY and secrets.compare_digest(x_api_key, settings.API_KEY):
        usuario = Usuario("integracion@idexud.edu.co", "Integración", ("ADMIN",), "api_key")
    elif settings.AUTH_MODE == "dev":
        rol = (x_dev_rol or "ADMIN").upper()
        rol = rol if rol in ROLES_VALIDOS else "ADMIN"
        usuario = Usuario(f"{rol.lower()}.dev@idexud.edu.co", f"Usuario {rol} (dev)", (rol,), "dev")
    else:
        raise _no_autorizado("Se requiere iniciar sesión.")

    request.state.usuario = usuario
    usuario_actual.set(usuario.email)
    ip_actual.set(request.client.host if request.client else None)
    return usuario


CurrentUser = Annotated[Usuario, Depends(get_current_user)]


def require_roles(*roles: str):
    """Dependencia: permite solo a los roles indicados (ADMIN siempre pasa)."""

    async def _verificar(usuario: CurrentUser) -> Usuario:
        if not usuario.tiene_rol(*roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Esta acción requiere uno de estos roles: {', '.join(roles)}.",
            )
        return usuario

    return Depends(_verificar)
