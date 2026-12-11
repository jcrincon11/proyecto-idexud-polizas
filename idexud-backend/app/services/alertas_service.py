"""
Motor de alertas.

Ciclo diario (lo ejecuta el scheduler, o un ADMIN a mano):
  1. actualizar_estados()     ACTIVA ⇄ POR_VENCER → VENCIDA según la fecha de hoy.
  2. alertas_vencimiento()    Una alerta por "umbral" (90, 30, 15, 7, 3, 1 días...).
  3. alertas_cartera()        Reintegros pendientes con demasiados días de mora.
Semanal (lunes):
  4. resumen_semanal()        Correo con lo que vence en los próximos 7 días.

Idempotencia: cada alerta se inserta con ON CONFLICT DO NOTHING sobre la
restricción uq_alerta_unica (póliza, tipo, umbral, canal, destinatario). Solo se
envía el correo si la fila se insertó: correr el ciclo dos veces no duplica nada.
"""

import logging
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.alerta import AlertaVencimiento, CanalAlerta, EstadoAlerta, TipoAlerta
from app.models.poliza import EstadoCartera, EstadoPoliza, Poliza
from app.services import configuracion_service as config
from app.services.correo import enviar_correo, pesos, plantilla, tabla

logger = logging.getLogger("idexud.alertas")

BANDEJA = "bandeja"  # destinatario de las alertas internas (canal SISTEMA)
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


@dataclass
class ResumenCiclo:
    vencidas: int = 0
    por_vencer: int = 0
    reactivadas: int = 0
    alertas_creadas: int = 0
    correos_enviados: int = 0
    correos_fallidos: int = 0
    detalles: list[str] = field(default_factory=list)

    def como_dict(self) -> dict:
        return self.__dict__.copy()


def _correos(texto: str | None) -> list[str]:
    return _EMAIL_RE.findall(texto or "")


def _umbral(dias: int, umbrales: list[int]) -> int | None:
    """Menor umbral que todavía cubre los días restantes (None si falta más que el mayor)."""
    candidatos = [u for u in umbrales if u >= dias]
    return min(candidatos) if candidatos else None


def _cargar_polizas():
    return select(Poliza).options(
        selectinload(Poliza.aseguradora),
        selectinload(Poliza.contratista),
        selectinload(Poliza.corredor),
        selectinload(Poliza.proyecto_siexud),
    )


# ─────────────────────────────────────────────────────────────────────────────
# 1. Estados
# ─────────────────────────────────────────────────────────────────────────────

async def actualizar_estados(db: AsyncSession, resumen: ResumenCiclo, hoy: date | None = None) -> list[Poliza]:
    """Devuelve las pólizas que acaban de vencer (para alertarlas)."""
    hoy = hoy or date.today()
    dias_por_vencer = int(await config.obtener(db, "dias_por_vencer"))
    vivas = (EstadoPoliza.ACTIVA, EstadoPoliza.POR_VENCER)

    polizas = (await db.execute(_cargar_polizas().where(Poliza.estado.in_(vivas)))).scalars().all()
    recien_vencidas = []
    for p in polizas:
        dias = (p.vigencia_hasta - hoy).days
        if dias < 0:
            p.estado = EstadoPoliza.VENCIDA
            resumen.vencidas += 1
            recien_vencidas.append(p)
        elif dias <= dias_por_vencer and p.estado == EstadoPoliza.ACTIVA:
            p.estado = EstadoPoliza.POR_VENCER
            resumen.por_vencer += 1
        elif dias > dias_por_vencer and p.estado == EstadoPoliza.POR_VENCER:
            p.estado = EstadoPoliza.ACTIVA  # se prorrogó
            resumen.reactivadas += 1
    await db.flush()
    return recien_vencidas


# ─────────────────────────────────────────────────────────────────────────────
# Registro + envío
# ─────────────────────────────────────────────────────────────────────────────

async def _registrar(
    db: AsyncSession, resumen: ResumenCiclo, *, poliza: Poliza, tipo: TipoAlerta,
    umbral: int, asunto: str, correos: list[str], cuerpo_html: str,
) -> None:
    ahora = datetime.now(timezone.utc)
    destinos = [(CanalAlerta.SISTEMA, BANDEJA)] + [(CanalAlerta.EMAIL, c) for c in sorted(set(correos))]
    for canal, destinatario in destinos:
        stmt = (
            pg_insert(AlertaVencimiento)
            .values(
                poliza_id=poliza.id, tipo=tipo, dias_restantes=umbral, canal=canal,
                destinatario=destinatario, asunto=asunto[:300],
                estado=EstadoAlerta.ENVIADA if canal == CanalAlerta.SISTEMA else EstadoAlerta.PENDIENTE,
                programada_para=ahora,
                enviada_at=ahora if canal == CanalAlerta.SISTEMA else None,
                leida=False,
            )
            .on_conflict_do_nothing(constraint="uq_alerta_unica")
            .returning(AlertaVencimiento.id)
        )
        alerta_id = (await db.execute(stmt)).scalar_one_or_none()
        if alerta_id is None:
            continue  # ya existía: no se repite
        resumen.alertas_creadas += 1
        if canal != CanalAlerta.EMAIL:
            continue
        resultado = await enviar_correo([destinatario], asunto, cuerpo_html)
        await db.execute(
            update(AlertaVencimiento)
            .where(AlertaVencimiento.id == alerta_id)
            .values(
                estado=EstadoAlerta.ENVIADA if resultado.ok else EstadoAlerta.FALLIDA,
                enviada_at=datetime.now(timezone.utc) if resultado.ok else None,
                mensaje_error=None if resultado.ok and settings.MAIL_ENABLED else resultado.detalle,
            )
        )
        if resultado.ok:
            resumen.correos_enviados += 1
        else:
            resumen.correos_fallidos += 1
    poliza.alertas_enviadas = (poliza.alertas_enviadas or 0) + 1


async def _destinatarios_vencimiento(db: AsyncSession, p: Poliza) -> list[str]:
    correos = list(_correos(settings.MAIL_DESTINATARIOS_ADMIN))
    correos += (await config.obtener(db, "destinatarios")).get("vencimiento", [])
    if p.proyecto_siexud is not None and await config.obtener(db, "notificar_supervisor"):
        correos += _correos(p.proyecto_siexud.correo_principal)
    if p.corredor is not None and await config.obtener(db, "notificar_corredor"):
        correos += _correos(p.corredor.email_principal)
    return correos


def _ficha(p: Poliza) -> str:
    filas = [
        ("Póliza", p.numero_poliza),
        ("Tipo", p.tipo.value.replace("_", " ").title()),
        ("Aseguradora", p.aseguradora.nombre if p.aseguradora else "—"),
        ("Contratista", p.contratista.nombre_razon_social if p.contratista else "—"),
        ("Contrato", p.numero_contrato or "—"),
        ("Valor asegurado", pesos(p.valor_asegurado)),
        ("Vence", p.vigencia_hasta.strftime("%d/%m/%Y")),
    ]
    if p.proyecto_siexud is not None:
        filas.insert(4, ("Proyecto SIEXUD", f"{p.proyecto_siexud.numero_interno} — {p.proyecto_siexud.nombre[:80]}"))
    return tabla(filas)


def _url_poliza(p: Poliza) -> str:
    return f"{settings.FRONTEND_URL.rstrip('/')}/polizas/{p.id}"


# ─────────────────────────────────────────────────────────────────────────────
# 2. Vencimiento
# ─────────────────────────────────────────────────────────────────────────────

async def alertas_vencimiento(db: AsyncSession, resumen: ResumenCiclo, recien_vencidas: list[Poliza],
                              hoy: date | None = None) -> None:
    hoy = hoy or date.today()
    umbrales = [int(u) for u in await config.obtener(db, "umbrales_alerta")]
    if not umbrales:
        return
    polizas = (await db.execute(
        _cargar_polizas().where(
            Poliza.estado.in_((EstadoPoliza.ACTIVA, EstadoPoliza.POR_VENCER)),
            Poliza.vigencia_hasta >= hoy,
        )
    )).scalars().all()

    for p in polizas:
        dias = (p.vigencia_hasta - hoy).days
        umbral = _umbral(dias, umbrales)
        if umbral is None:
            continue
        cuando = "hoy" if dias == 0 else ("mañana" if dias == 1 else f"en {dias} días")
        asunto = f"Póliza {p.numero_poliza} vence {cuando}"
        cuerpo = plantilla(
            f"La póliza vence {cuando}",
            f"<p>La siguiente póliza vence el <b>{p.vigencia_hasta:%d/%m/%Y}</b>. "
            f"Gestione la renovación o prórroga con el corredor antes de esa fecha.</p>{_ficha(p)}",
            "Ver póliza", _url_poliza(p),
        )
        await _registrar(db, resumen, poliza=p, tipo=TipoAlerta.VENCIMIENTO, umbral=umbral,
                         asunto=asunto, correos=await _destinatarios_vencimiento(db, p), cuerpo_html=cuerpo)

    for p in recien_vencidas:
        asunto = f"Póliza {p.numero_poliza} VENCIDA"
        cuerpo = plantilla(
            "Póliza vencida",
            f"<p>La póliza venció el <b>{p.vigencia_hasta:%d/%m/%Y}</b> y quedó en estado VENCIDA. "
            f"Si el contrato sigue en ejecución, el riesgo está <b>sin cobertura</b>.</p>{_ficha(p)}",
            "Ver póliza", _url_poliza(p),
        )
        await _registrar(db, resumen, poliza=p, tipo=TipoAlerta.VENCIDA, umbral=0,
                         asunto=asunto, correos=await _destinatarios_vencimiento(db, p), cuerpo_html=cuerpo)


# ─────────────────────────────────────────────────────────────────────────────
# 3. Cartera
# ─────────────────────────────────────────────────────────────────────────────

async def alertas_cartera(db: AsyncSession, resumen: ResumenCiclo, hoy: date | None = None) -> None:
    hoy = hoy or date.today()
    limite = int(await config.obtener(db, "dias_alerta_cartera"))
    if limite <= 0:
        return
    destinos = _correos(settings.MAIL_DESTINATARIOS_ADMIN) + (await config.obtener(db, "destinatarios")).get("cartera", [])
    polizas = (await db.execute(
        _cargar_polizas().where(
            Poliza.estado_cartera.in_((EstadoCartera.PENDIENTE_REINTEGRO, EstadoCartera.ABONADO)),
            Poliza.orden_pago_fecha.is_not(None),
        )
    )).scalars().all()
    for p in polizas:
        mora = (hoy - p.orden_pago_fecha).days
        if mora < limite:
            continue
        tramo = (mora // limite) * limite  # 60, 120, 180... → una alerta por tramo
        asunto = f"Reintegro pendiente hace {mora} días — póliza {p.numero_poliza}"
        cuerpo = plantilla(
            "Reintegro de prima pendiente",
            f"<p>La prima de esta póliza se pagó con la orden <b>{p.orden_pago_numero or 's/n'}</b> "
            f"del {p.orden_pago_fecha:%d/%m/%Y} y el centro de costos "
            f"<b>{p.centro_costo_solicitante or 'sin definir'}</b> aún no la reintegra "
            f"(<b>{mora} días</b>).</p>{_ficha(p)}",
            "Ver cartera", f"{settings.FRONTEND_URL.rstrip('/')}/cartera",
        )
        await _registrar(db, resumen, poliza=p, tipo=TipoAlerta.CARTERA, umbral=tramo,
                         asunto=asunto, correos=destinos, cuerpo_html=cuerpo)


# ─────────────────────────────────────────────────────────────────────────────
# Ciclo completo y resumen semanal
# ─────────────────────────────────────────────────────────────────────────────

async def ejecutar_ciclo(db: AsyncSession, hoy: date | None = None) -> ResumenCiclo:
    resumen = ResumenCiclo()
    recien_vencidas = await actualizar_estados(db, resumen, hoy)
    await alertas_vencimiento(db, resumen, recien_vencidas, hoy)
    await alertas_cartera(db, resumen, hoy)
    await db.commit()
    logger.info("Ciclo de alertas: %s", resumen.como_dict())
    return resumen


async def resumen_semanal(db: AsyncSession, hoy: date | None = None) -> dict:
    hoy = hoy or date.today()
    if not await config.obtener(db, "resumen_semanal"):
        return {"enviado": False, "motivo": "Resumen semanal desactivado en Configuración."}
    destinos = _correos(settings.MAIL_DESTINATARIOS_ADMIN) + (await config.obtener(db, "destinatarios")).get("resumen", [])
    if not destinos:
        return {"enviado": False, "motivo": "No hay destinatarios configurados para el resumen."}

    vencen = (await db.execute(
        _cargar_polizas().where(
            Poliza.estado.in_((EstadoPoliza.ACTIVA, EstadoPoliza.POR_VENCER)),
            Poliza.vigencia_hasta.between(hoy, date.fromordinal(hoy.toordinal() + 7)),
        ).order_by(Poliza.vigencia_hasta)
    )).scalars().all()
    cartera = (await db.execute(
        select(Poliza).where(Poliza.estado_cartera == EstadoCartera.PENDIENTE_REINTEGRO)
    )).scalars().all()

    if vencen:
        filas = "".join(
            f"<tr><td style='padding:6px 10px 6px 0'>{p.vigencia_hasta:%d/%m}</td>"
            f"<td style='padding:6px 10px 6px 0'><b>{p.numero_poliza}</b></td>"
            f"<td style='padding:6px 0'>{(p.contratista.nombre_razon_social if p.contratista else '')[:40]}</td></tr>"
            for p in vencen
        )
        lista = f"<table role='presentation' style='border-collapse:collapse'>{filas}</table>"
    else:
        lista = "<p>No vence ninguna póliza esta semana. 🎉</p>"
    total_cartera = sum(float(p.valor_prima or 0) for p in cartera)
    cuerpo = plantilla(
        f"Resumen semanal — {hoy:%d/%m/%Y}",
        f"<p><b>{len(vencen)}</b> pólizas vencen en los próximos 7 días:</p>{lista}"
        f"<p style='margin-top:20px'>Cartera pendiente de reintegro: <b>{len(cartera)}</b> pólizas "
        f"por <b>{pesos(total_cartera)}</b>.</p>",
        "Abrir el tablero", settings.FRONTEND_URL,
    )
    resultado = await enviar_correo(destinos, f"Resumen semanal de pólizas IDEXUD — {hoy:%d/%m/%Y}", cuerpo)
    return {"enviado": resultado.ok, "detalle": resultado.detalle, "polizas_que_vencen": len(vencen)}
