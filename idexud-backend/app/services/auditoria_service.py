"""
Auditoría automática.

Un listener `after_flush` de SQLAlchemy revisa los objetos creados, modificados
y eliminados en cada flush y escribe una fila en `auditoria` con el usuario de
la petición (app.core.contexto) y el detalle de los cambios (antes/después).

Ventaja: ningún endpoint tiene que acordarse de auditar; cualquier cambio en
las entidades registradas queda en la bitácora, incluidos los que hace el
scheduler (usuario "sistema").
"""

import enum
import logging
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import event, inspect, insert
from sqlalchemy.orm import Session

from app.core.contexto import ip_actual, usuario_actual
from app.models.auditoria import Auditoria

logger = logging.getLogger("idexud.auditoria")

# Campos que no aportan a la bitácora
_IGNORAR = {"created_at", "updated_at", "alertas_enviadas"}

# Campos de póliza que pertenecen a la gestión de cartera
_CAMPOS_CARTERA = {
    "estado_cartera", "orden_pago_numero", "orden_pago_fecha",
    "enlace_soporte_pago", "centro_costo_solicitante", "centro_costo_pagador",
}


def _serializar(valor):
    if isinstance(valor, enum.Enum):
        return valor.value
    if isinstance(valor, (date, datetime)):
        return valor.isoformat()
    if isinstance(valor, Decimal):
        return float(valor)
    if isinstance(valor, (str, int, float, bool)) or valor is None:
        return valor
    return str(valor)


def _entidad_y_poliza(obj) -> tuple[str, int | None]:
    nombre = obj.__tablename__
    if nombre == "polizas":
        return "poliza", obj.id
    return _NOMBRES_ENTIDAD.get(nombre, nombre), getattr(obj, "poliza_id", None)


_NOMBRES_ENTIDAD = {
    "anexos": "anexo",
    "aseguradoras": "aseguradora",
    "checklist_expedicion": "checklist",
    "corredores": "corredor",
    "documentos": "documento",
    "siniestros": "siniestro",
    "requisitos_cobertura": "requisito_cobertura",
    "configuracion_sistema": "configuracion",
}


def _cambios(obj) -> dict:
    estado = inspect(obj)
    cambios = {}
    for attr in estado.mapper.column_attrs:
        if attr.key in _IGNORAR:
            continue
        hist = estado.attrs[attr.key].history
        if hist.has_changes():
            antes = hist.deleted[0] if hist.deleted else None
            despues = hist.added[0] if hist.added else None
            if antes != despues:
                cambios[attr.key] = {"antes": _serializar(antes), "despues": _serializar(despues)}
    return cambios


def _valores(obj) -> dict:
    estado = inspect(obj)
    return {
        a.key: {"antes": None, "despues": _serializar(getattr(obj, a.key))}
        for a in estado.mapper.column_attrs
        if a.key not in _IGNORAR and getattr(obj, a.key) is not None
    }


def _descripcion(accion: str, entidad: str, obj, cambios: dict) -> str:
    if entidad == "poliza":
        numero = getattr(obj, "numero_poliza", "")
        if accion == "ACTUALIZAR" and "estado" in cambios:
            return f"Póliza {numero}: estado {cambios['estado']['antes']} → {cambios['estado']['despues']}"
        if accion == "ACTUALIZAR" and set(cambios) <= _CAMPOS_CARTERA:
            return f"Póliza {numero}: actualización de cartera"
        return {"CREAR": f"Póliza {numero} creada", "ELIMINAR": f"Póliza {numero} eliminada"}.get(
            accion, f"Póliza {numero} actualizada ({', '.join(sorted(cambios))})"
        )
    verbo = {"CREAR": "creado", "ACTUALIZAR": "actualizado", "ELIMINAR": "eliminado"}[accion]
    return f"{entidad.capitalize()} {verbo}"


def _registros(session: Session) -> list[dict]:
    from app.services.auditoria_registro import ENTIDADES_AUDITADAS

    filas = []
    for accion, objetos in (("CREAR", session.new), ("ACTUALIZAR", session.dirty), ("ELIMINAR", session.deleted)):
        for obj in objetos:
            if not isinstance(obj, ENTIDADES_AUDITADAS):
                continue
            if accion == "ACTUALIZAR":
                if not session.is_modified(obj, include_collections=False):
                    continue
                cambios = _cambios(obj)
                if not cambios:
                    continue
            elif accion == "CREAR":
                cambios = _valores(obj)
            else:
                cambios = None
            entidad, poliza_id = _entidad_y_poliza(obj)
            filas.append(
                {
                    "accion": accion,
                    "entidad": entidad,
                    "obj": obj,
                    "poliza_id": poliza_id,
                    "cambios": cambios,
                }
            )
    return filas


def _antes_del_flush(session: Session, flush_context, instances):
    # Las diferencias se calculan ANTES del flush (después ya no hay historial)
    session.info["_auditoria_pendiente"] = _registros(session)


def _despues_del_flush(session: Session, flush_context):
    pendientes = session.info.pop("_auditoria_pendiente", [])
    if not pendientes:
        return
    usuario = usuario_actual.get()
    ip = ip_actual.get()
    valores = []
    for p in pendientes:
        obj = p["obj"]
        entidad_id = getattr(obj, "id", None)
        poliza_id = p["poliza_id"] if p["entidad"] != "poliza" else entidad_id
        valores.append(
            {
                "usuario": usuario,
                "accion": p["accion"],
                "entidad": p["entidad"],
                "entidad_id": entidad_id,
                "poliza_id": poliza_id,
                "descripcion": _descripcion(p["accion"], p["entidad"], obj, p["cambios"] or {})[:500],
                "cambios": p["cambios"],
                "ip": ip,
            }
        )
    session.connection().execute(insert(Auditoria.__table__), valores)


def registrar_evento(session: Session, *, accion: str, entidad: str, descripcion: str,
                     entidad_id: int | None = None, poliza_id: int | None = None,
                     cambios: dict | None = None) -> None:
    """Para acciones que no son un cambio de fila (descargas, envíos, IA...)."""
    session.add(
        Auditoria(
            usuario=usuario_actual.get(), ip=ip_actual.get(), accion=accion,
            entidad=entidad, entidad_id=entidad_id, poliza_id=poliza_id,
            descripcion=descripcion[:500], cambios=cambios,
        )
    )


def activar_auditoria() -> None:
    if not event.contains(Session, "before_flush", _antes_del_flush):
        event.listen(Session, "before_flush", _antes_del_flush)
        event.listen(Session, "after_flush", _despues_del_flush)
        logger.info("Auditoría automática activada.")
