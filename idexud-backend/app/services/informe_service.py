"""
Informe ejecutivo mensual en PDF (N-13).

Lo usan el endpoint GET /reportes/informe.pdf y la tarea programada que lo
envía por correo el día 1 de cada mes.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.poliza import EstadoCartera, EstadoPoliza, Poliza
from app.services import cobertura_service, pdf_service, riesgo_service
from app.services import configuracion_service as config
from app.services.correo import enviar_correo, pesos, plantilla

MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre")


def periodo(fecha: date) -> str:
    """'Diciembre 2026' sin depender del locale del servidor."""
    return f"{MESES[fecha.month - 1].capitalize()} {fecha.year}"


async def generar(db: AsyncSession, hoy: date | None = None) -> bytes:
    hoy = hoy or date.today()
    polizas = (await db.execute(select(Poliza).options(
        selectinload(Poliza.aseguradora), selectinload(Poliza.contratista),
        selectinload(Poliza.corredor), selectinload(Poliza.proyecto_siexud),
    ))).scalars().all()
    vivas = [p for p in polizas if p.estado in (EstadoPoliza.ACTIVA, EstadoPoliza.POR_VENCER)]
    vencen = sorted((p for p in vivas if (p.vigencia_hasta - hoy).days <= 60), key=lambda p: p.vigencia_hasta)
    pendientes = [p for p in polizas if p.estado_cartera == EstadoCartera.PENDIENTE_REINTEGRO]
    riesgo = await riesgo_service.calcular(db)
    cobertura = [e for e in await cobertura_service.evaluar_todos(db) if e.semaforo in ("ROJO", "AMARILLO")]

    kpis = [
        ("Pólizas vigentes", str(len(vivas))),
        ("Valor asegurado", pesos(sum(p.valor_asegurado or 0 for p in vivas))),
        ("Vencen en 60 días", str(len(vencen))),
        ("Cartera pendiente", pesos(sum(p.valor_prima or 0 for p in pendientes))),
        ("Riesgo crítico/alto", str(riesgo["distribucion"]["CRITICO"] + riesgo["distribucion"]["ALTO"])),
    ]
    return pdf_service.informe_mensual(
        periodo(hoy), kpis,
        [[p.vigencia_hasta.strftime("%d/%m/%Y"), p.numero_poliza, p.tipo.value,
          p.contratista.nombre_razon_social if p.contratista else "", pesos(p.valor_asegurado)] for p in vencen],
        [[p.numero_poliza, p.centro_costo_solicitante or "—", p.orden_pago_numero or "—",
          str((hoy - p.orden_pago_fecha).days) if p.orden_pago_fecha else "—", pesos(p.valor_prima)]
         for p in pendientes],
        [[r["numero_poliza"], r["nivel"], str(r["puntaje"]), "; ".join(r["razones"]) or "—"]
         for r in riesgo["polizas"][:15]],
        [[f"{e.numero_interno} — {e.nombre[:70]}", e.semaforo,
          "; ".join(pr for a in e.amparos for pr in a.problemas)] for e in cobertura[:20]],
    )


async def enviar_mensual(db: AsyncSession, hoy: date | None = None) -> dict:
    hoy = hoy or date.today()
    if not await config.obtener(db, "informe_mensual"):
        return {"enviado": False, "motivo": "Informe mensual desactivado en Configuración."}
    destinos = [c.strip() for c in settings.MAIL_DESTINATARIOS_ADMIN.split(",") if c.strip()]
    destinos += (await config.obtener(db, "destinatarios")).get("informe", [])
    if not destinos:
        return {"enviado": False, "motivo": "No hay destinatarios para el informe mensual."}

    contenido = await generar(db, hoy)
    nombre = f"informe-idexud-{hoy:%Y-%m}.pdf"
    cuerpo = plantilla(
        f"Informe ejecutivo — {periodo(hoy)}",
        "<p>Adjunto el informe mensual de pólizas y cartera de IDEXUD: indicadores, "
        "pólizas que vencen en los próximos 60 días, cartera pendiente de reintegro, "
        "índice de riesgo y proyectos con cobertura incompleta.</p>",
        "Abrir el tablero", f"{settings.FRONTEND_URL}/tablero",
    )
    r = await enviar_correo(destinos, f"Informe ejecutivo IDEXUD — {periodo(hoy)}", cuerpo,
                            adjuntos=[(nombre, contenido, "application/pdf")])
    return {"enviado": r.ok, "detalle": r.detalle, "destinatarios": len(destinos), "kb": len(contenido) // 1024}
