"""
Integración con SECOP II (datos abiertos de datos.gov.co, API Socrata).

sincronizar_secop()   Descarga los contratos donde la Universidad Distrital es el
                      contratista (documento_proveedor = NIT UD), los guarda en
                      contratos_secop y los empareja con los proyectos SIEXUD.
hallazgos()           Compara cada pareja SECOP ↔ SIEXUD (y las pólizas del
                      proyecto) y devuelve las diferencias que alguien debe revisar.
"""

import logging
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation

import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.poliza import EstadoPoliza, Poliza
from app.models.proyecto_siexud import ProyectoSiexud
from app.models.secop import ContratoSecop
from app.services import emparejamiento as emp

logger = logging.getLogger("idexud.secop")

_LOTE = 1000
_MAX_LOTES = 20


def _fecha(valor: str | None) -> date | None:
    if not valor:
        return None
    try:
        return datetime.fromisoformat(valor[:19]).date()
    except ValueError:
        return None


def _decimal(valor) -> Decimal | None:
    try:
        return Decimal(str(valor)) if valor not in (None, "") else None
    except InvalidOperation:
        return None


def _mapear(r: dict) -> dict:
    url = r.get("urlproceso")
    return {
        "id_contrato": r["id_contrato"],
        "referencia": (r.get("referencia_del_contrato") or "")[:300] or None,
        "proceso_de_compra": r.get("proceso_de_compra"),
        "nombre_entidad": (r.get("nombre_entidad") or "Sin nombre")[:300],
        "nit_entidad": r.get("nit_entidad"),
        "departamento": r.get("departamento"),
        "ciudad": r.get("ciudad"),
        "objeto": r.get("objeto_del_contrato"),
        "estado": r.get("estado_contrato"),
        "valor": _decimal(r.get("valor_del_contrato")),
        "fecha_firma": _fecha(r.get("fecha_de_firma")),
        "fecha_inicio": _fecha(r.get("fecha_de_inicio_del_contrato")),
        "fecha_fin": _fecha(r.get("fecha_de_fin_del_contrato")),
        "dias_adicionados": int(_decimal(r.get("dias_adicionados")) or 0),
        "url": (url.get("url") if isinstance(url, dict) else url),
        "crudo": r,
        "sincronizado_at": datetime.now(timezone.utc),
    }


async def descargar() -> list[dict]:
    registros: list[dict] = []
    async with httpx.AsyncClient(timeout=60, headers={"User-Agent": "idexud-polizas/2.0"}) as cliente:
        for lote in range(_MAX_LOTES):
            resp = await cliente.get(settings.SECOP_DATASET_URL, params={
                "$where": f"documento_proveedor like '{settings.NIT_UNIVERSIDAD}%'",
                "$order": "id_contrato",
                "$limit": _LOTE,
                "$offset": lote * _LOTE,
            })
            resp.raise_for_status()
            datos = resp.json()
            registros.extend(datos)
            if len(datos) < _LOTE:
                break
    return registros


def _texto_numero(c: ContratoSecop | dict) -> str:
    get = c.get if isinstance(c, dict) else lambda k: getattr(c, k)
    ref = get("referencia") or ""
    if ref.upper().startswith("CO1."):  # referencia = id interno de SECOP: no aporta
        ref = ""
    firma = get("fecha_firma")
    return f"{ref} {firma.year if firma else ''}".strip()


async def sincronizar_secop(db: AsyncSession) -> dict:
    crudos = await descargar()
    filas = [_mapear(r) for r in crudos if r.get("id_contrato")]
    for fila in filas:
        stmt = pg_insert(ContratoSecop).values(**fila)
        actualizar = {k: stmt.excluded[k] for k in fila if k != "id_contrato"}
        await db.execute(stmt.on_conflict_do_update(index_elements=["id_contrato"], set_=actualizar))
    await db.flush()

    proyectos = await emp.cargar_proyectos(db)
    contratos = (await db.execute(
        select(ContratoSecop).where(ContratoSecop.emparejado_manual.is_(False))
    )).scalars().all()
    emparejados = 0
    for c in contratos:
        candidatos = emp.mejores(_texto_numero(c), c.nombre_entidad, c.valor, proyectos, limite=2)
        if emp.es_automatico(candidatos):
            c.proyecto_siexud_id = candidatos[0].proyecto_id
            c.puntaje_emparejamiento = candidatos[0].puntaje
            emparejados += 1
        else:
            c.proyecto_siexud_id = None
            c.puntaje_emparejamiento = candidatos[0].puntaje if candidatos else None
    await db.commit()
    resultado = {"contratos_descargados": len(filas), "emparejados_con_siexud": emparejados}
    logger.info("Sincronización SECOP: %s", resultado)
    return resultado


@dataclass
class Hallazgo:
    severidad: str          # alta | media | baja
    tipo: str               # VALOR | FECHA_FIN | PRORROGA_SIN_ANEXO | PRORROGA_NO_REGISTRADA
    mensaje: str
    proyecto_id: int
    proyecto: str
    contrato_secop: str
    url_secop: str | None
    poliza_id: int | None = None

    def como_dict(self) -> dict:
        return self.__dict__.copy()


async def hallazgos(db: AsyncSession) -> list[dict]:
    filas = (await db.execute(
        select(ContratoSecop, ProyectoSiexud)
        .join(ProyectoSiexud, ProyectoSiexud.id == ContratoSecop.proyecto_siexud_id)
    )).all()
    polizas = (await db.execute(
        select(Poliza).where(
            Poliza.proyecto_siexud_id.is_not(None),
            Poliza.estado.in_((EstadoPoliza.ACTIVA, EstadoPoliza.POR_VENCER, EstadoPoliza.VENCIDA)),
        )
    )).scalars().all()
    por_proyecto: dict[int, list[Poliza]] = {}
    for p in polizas:
        por_proyecto.setdefault(p.proyecto_siexud_id, []).append(p)

    salida: list[Hallazgo] = []
    for c, py in filas:
        base = dict(proyecto_id=py.id, proyecto=f"{py.numero_interno} — {py.nombre[:90]}",
                    contrato_secop=c.referencia or c.id_contrato, url_secop=c.url)
        if c.valor and py.valor_vigente and float(c.valor) > 0 and float(py.valor_vigente) > 0:
            dif = abs(float(c.valor) - float(py.valor_vigente)) / float(py.valor_vigente)
            if dif > 0.01:
                salida.append(Hallazgo(
                    "media", "VALOR",
                    f"Valor en SECOP ${float(c.valor):,.0f} vs SIEXUD ${float(py.valor_vigente):,.0f} "
                    f"({dif:.0%} de diferencia).".replace(",", "."), **base))
        if c.fecha_fin and py.fecha_fin_vigente and abs((c.fecha_fin - py.fecha_fin_vigente).days) > 3:
            salida.append(Hallazgo(
                "media", "FECHA_FIN",
                f"Fin del contrato en SECOP {c.fecha_fin:%d/%m/%Y} vs SIEXUD {py.fecha_fin_vigente:%d/%m/%Y}.",
                **base))
        if c.dias_adicionados > 0 and not py.prorrogado:
            salida.append(Hallazgo(
                "media", "PRORROGA_NO_REGISTRADA",
                f"SECOP registra {c.dias_adicionados} días adicionados pero SIEXUD no marca prórroga.",
                **base))
        fin_real = max(d for d in (c.fecha_fin, py.fecha_fin_vigente) if d) if (c.fecha_fin or py.fecha_fin_vigente) else None
        for p in por_proyecto.get(py.id, []):
            if fin_real and p.vigencia_hasta < fin_real:
                salida.append(Hallazgo(
                    "alta", "PRORROGA_SIN_ANEXO",
                    f"La póliza {p.numero_poliza} vence el {p.vigencia_hasta:%d/%m/%Y} pero el contrato "
                    f"termina el {fin_real:%d/%m/%Y}: falta un anexo de prórroga.",
                    poliza_id=p.id, **base))
    orden = {"alta": 0, "media": 1, "baja": 2}
    salida.sort(key=lambda h: orden[h.severidad])
    return [h.como_dict() for h in salida]
