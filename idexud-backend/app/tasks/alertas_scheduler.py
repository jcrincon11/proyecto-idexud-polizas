"""
Programador de tareas (APScheduler, en el mismo proceso que FastAPI).

  06:00 diario   → ciclo de alertas (estados + vencimiento + cartera)
  07:30 lunes    → resumen semanal por correo
  02:00 diario   → sincronización SIEXUD     (si está activada en Configuración)
  03:00 domingo  → sincronización SECOP II   (si está activada en Configuración)

Si el servidor estuvo apagado a la hora programada, el job se ejecuta al
arrancar (misfire_grace_time + coalesce), así no se pierde un día de alertas.
"""

import logging
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.config import settings

logger = logging.getLogger("idexud.scheduler")

_scheduler: AsyncIOScheduler | None = None
_ultimas_ejecuciones: dict[str, dict] = {}


async def _registrar(nombre: str, corrutina):
    inicio = datetime.now()
    try:
        resultado = await corrutina
        _ultimas_ejecuciones[nombre] = {"inicio": inicio.isoformat(), "ok": True, "resultado": resultado}
    except Exception as exc:  # noqa: BLE001 — un job fallido no debe tumbar el scheduler
        logger.exception("Job '%s' falló", nombre)
        _ultimas_ejecuciones[nombre] = {"inicio": inicio.isoformat(), "ok": False, "error": str(exc)[:300]}


async def job_alertas():
    from app.db.session import AsyncSessionLocal
    from app.services.alertas_service import ejecutar_ciclo

    async def _run():
        async with AsyncSessionLocal() as db:
            return (await ejecutar_ciclo(db)).como_dict()

    await _registrar("alertas", _run())


async def job_resumen():
    from app.db.session import AsyncSessionLocal
    from app.services.alertas_service import resumen_semanal

    async def _run():
        async with AsyncSessionLocal() as db:
            return await resumen_semanal(db)

    await _registrar("resumen_semanal", _run())


async def job_informe():
    from app.db.session import AsyncSessionLocal
    from app.services.informe_service import enviar_mensual

    async def _run():
        async with AsyncSessionLocal() as db:
            return await enviar_mensual(db)

    await _registrar("informe_mensual", _run())


async def job_siexud():
    from app.db.session import AsyncSessionLocal
    from app.services import configuracion_service as config
    from app.services.integracion_siexud import sincronizar_proyectos_siexud

    async def _run():
        async with AsyncSessionLocal() as db:
            if not (await config.obtener(db, "sincronizacion_automatica")).get("siexud"):
                return {"omitido": "desactivado en Configuración"}
            return await sincronizar_proyectos_siexud(db)

    await _registrar("siexud", _run())


async def job_secop():
    from app.db.session import AsyncSessionLocal
    from app.services import configuracion_service as config
    from app.services.secop_service import sincronizar_secop

    async def _run():
        async with AsyncSessionLocal() as db:
            if not (await config.obtener(db, "sincronizacion_automatica")).get("secop"):
                return {"omitido": "desactivado en Configuración"}
            return await sincronizar_secop(db)

    await _registrar("secop", _run())


JOBS = {
    "alertas": (job_alertas, CronTrigger(hour=6, minute=0, timezone=settings.TIMEZONE)),
    "resumen_semanal": (job_resumen, CronTrigger(day_of_week="mon", hour=7, minute=30, timezone=settings.TIMEZONE)),
    "informe_mensual": (job_informe, CronTrigger(day=1, hour=7, minute=0, timezone=settings.TIMEZONE)),
    "siexud": (job_siexud, CronTrigger(hour=2, minute=0, timezone=settings.TIMEZONE)),
    "secop": (job_secop, CronTrigger(day_of_week="sun", hour=3, minute=0, timezone=settings.TIMEZONE)),
}


def iniciar_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        return
    _scheduler = AsyncIOScheduler(timezone=settings.TIMEZONE)
    for nombre, (funcion, trigger) in JOBS.items():
        _scheduler.add_job(
            funcion, trigger, id=nombre, name=nombre,
            misfire_grace_time=6 * 3600, coalesce=True, max_instances=1,
        )
    _scheduler.start()
    logger.info("Scheduler iniciado con %d tareas.", len(JOBS))


def detener_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None


def estado_scheduler() -> dict:
    activo = _scheduler is not None and _scheduler.running
    tareas = []
    if activo:
        for job in _scheduler.get_jobs():
            tareas.append({
                "id": job.id,
                "proxima_ejecucion": job.next_run_time.isoformat() if job.next_run_time else None,
                "ultima_ejecucion": _ultimas_ejecuciones.get(job.id),
            })
    return {"activo": activo, "zona_horaria": settings.TIMEZONE, "tareas": tareas}


async def ejecutar_ahora(nombre: str) -> dict | None:
    if nombre not in JOBS:
        raise KeyError(nombre)
    await JOBS[nombre][0]()
    return _ultimas_ejecuciones.get(nombre)
