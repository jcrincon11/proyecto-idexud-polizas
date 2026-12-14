"""
Contexto de la petición actual (usuario e IP) accesible desde cualquier capa,
incluido el listener de auditoría, sin tener que pasarlo como parámetro.
"""

from contextvars import ContextVar

usuario_actual: ContextVar[str] = ContextVar("usuario_actual", default="sistema")
ip_actual: ContextVar[str | None] = ContextVar("ip_actual", default=None)
