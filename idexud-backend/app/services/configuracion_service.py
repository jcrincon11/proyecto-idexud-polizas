"""
Parámetros del sistema editables desde la pantalla de Configuración.
Si una clave no está guardada en BD se usa el valor por defecto de DEFAULTS.
"""

from copy import deepcopy
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.configuracion import ConfiguracionSistema

DEFAULTS: dict[str, dict[str, Any]] = {
    "umbrales_alerta": {
        "valor": settings.alert_days,
        "descripcion": "Días antes del vencimiento en los que se envía alerta.",
    },
    "dias_por_vencer": {
        "valor": 30,
        "descripcion": "Una póliza pasa a POR_VENCER cuando le quedan estos días o menos.",
    },
    "dias_alerta_cartera": {
        "valor": 60,
        "descripcion": "Días sin reintegro (desde la orden de pago) para alertar a Financiera.",
    },
    "destinatarios": {
        "valor": {
            "vencimiento": [],   # correos adicionales para alertas de vencimiento
            "cartera": [],       # correos de Financiera
            "resumen": [],       # quién recibe el resumen semanal
            "informe": [],       # quién recibe el informe mensual en PDF (dirección)
        },
        "descripcion": "Correos que reciben copia de cada tipo de alerta.",
    },
    "notificar_supervisor": {
        "valor": True,
        "descripcion": "Enviar las alertas al supervisor del proyecto SIEXUD.",
    },
    "notificar_corredor": {
        "valor": True,
        "descripcion": "Enviar las alertas de vencimiento al corredor de la póliza.",
    },
    "resumen_semanal": {
        "valor": True,
        "descripcion": "Enviar los lunes un resumen de lo que vence en la semana.",
    },
    "informe_mensual": {
        "valor": True,
        "descripcion": "Enviar el día 1 de cada mes el informe ejecutivo en PDF.",
    },
    "requisitos_cobertura_defecto": {
        "valor": [
            {"tipo": "CUMPLIMIENTO", "porcentaje_valor": 10, "meses_posteriores": 6},
        ],
        "descripcion": (
            "Amparos exigidos por defecto a todo contrato que no tenga requisitos "
            "propios (porcentaje del valor vigente y meses de cobertura posteriores "
            "al fin del contrato)."
        ),
    },
    "sincronizacion_automatica": {
        "valor": {"siexud": True, "secop": True},
        "descripcion": "Sincronizar SIEXUD (diario) y SECOP II (semanal) automáticamente.",
    },
    "pesos_riesgo": {
        "valor": {"vencimiento": 35, "cobertura": 30, "cartera": 15, "valor": 10, "historial": 10},
        "descripcion": "Peso de cada factor en el índice de riesgo (suman 100).",
    },
}


async def obtener(db: AsyncSession, clave: str) -> Any:
    fila = await db.get(ConfiguracionSistema, clave)
    if fila is not None:
        return fila.valor
    return deepcopy(DEFAULTS[clave]["valor"])


async def obtener_todo(db: AsyncSession) -> list[dict]:
    guardados = {
        f.clave: f for f in (await db.execute(select(ConfiguracionSistema))).scalars()
    }
    salida = []
    for clave, meta in DEFAULTS.items():
        fila = guardados.get(clave)
        salida.append(
            {
                "clave": clave,
                "valor": fila.valor if fila else deepcopy(meta["valor"]),
                "por_defecto": deepcopy(meta["valor"]),
                "descripcion": meta["descripcion"],
                "modificado_por": fila.modificado_por if fila else None,
                "updated_at": fila.updated_at.isoformat() if fila else None,
            }
        )
    return salida


async def guardar(db: AsyncSession, clave: str, valor: Any, usuario: str) -> None:
    if clave not in DEFAULTS:
        raise KeyError(clave)
    fila = await db.get(ConfiguracionSistema, clave)
    if fila is None:
        db.add(ConfiguracionSistema(clave=clave, valor=valor, modificado_por=usuario))
    else:
        fila.valor = valor
        fila.modificado_por = usuario
