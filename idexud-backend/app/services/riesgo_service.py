"""
Índice de riesgo (0-100) por póliza y por proyecto.

Factores (cada uno 0-100), ponderados con los pesos de Configuración:
  vencimiento  qué tan cerca está de vencer (o si ya venció con el contrato vivo)
  cobertura    semáforo del contrato (ROJO/AMARILLO) o póliza sin proyecto vinculado
  cartera      días de mora del reintegro frente al límite configurado
  valor        exposición: valor asegurado en escala logarítmica
  historial    % de pólizas del mismo corredor/aseguradora que se dejaron vencer

Cada resultado incluye el detalle de factores para que el número sea explicable.
"""

import math
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.poliza import EstadoCartera, EstadoPoliza, Poliza
from app.services import configuracion_service as config
from app.services.cobertura_service import evaluar_todos

_ACTIVAS = (EstadoPoliza.ACTIVA, EstadoPoliza.POR_VENCER, EstadoPoliza.VENCIDA)


def _factor_vencimiento(dias: int) -> float:
    for limite, puntos in ((0, 100), (7, 90), (15, 75), (30, 55), (60, 30), (90, 15)):
        if dias <= limite:
            return puntos
    return 0


def _nivel(puntaje: float) -> str:
    return "CRITICO" if puntaje >= 70 else "ALTO" if puntaje >= 45 else "MEDIO" if puntaje >= 25 else "BAJO"


async def calcular(db: AsyncSession, hoy: date | None = None) -> dict:
    hoy = hoy or date.today()
    pesos = await config.obtener(db, "pesos_riesgo")
    total_pesos = sum(pesos.values()) or 1
    limite_cartera = int(await config.obtener(db, "dias_alerta_cartera")) or 60

    todas = (await db.execute(
        select(Poliza).options(selectinload(Poliza.aseguradora), selectinload(Poliza.corredor),
                               selectinload(Poliza.contratista), selectinload(Poliza.proyecto_siexud))
    )).scalars().all()

    # Historial: tasa de vencimiento por corredor y por aseguradora
    def tasa(clave):
        totales, vencidas = {}, {}
        for p in todas:
            k = clave(p)
            if k is None:
                continue
            totales[k] = totales.get(k, 0) + 1
            vencidas[k] = vencidas.get(k, 0) + (p.estado == EstadoPoliza.VENCIDA)
        return {k: vencidas[k] / totales[k] for k in totales}

    tasa_corredor = tasa(lambda p: p.corredor_id)
    tasa_aseguradora = tasa(lambda p: p.aseguradora_id)

    semaforos = {e.proyecto_id: e.semaforo for e in await evaluar_todos(db)}
    max_valor = max((float(p.valor_asegurado or 0) for p in todas), default=1) or 1

    resultados = []
    for p in todas:
        if p.estado not in _ACTIVAS:
            continue
        dias = (p.vigencia_hasta - hoy).days
        contrato_vivo = (p.proyecto_siexud is None or p.proyecto_siexud.fecha_fin_vigente is None
                         or p.proyecto_siexud.fecha_fin_vigente >= hoy)
        if dias < 0 and not contrato_vivo:
            continue  # venció junto con el contrato: ya no es un riesgo activo

        factores = {"vencimiento": _factor_vencimiento(dias)}
        if p.proyecto_siexud_id is None:
            factores["cobertura"] = 40
        else:
            factores["cobertura"] = {"ROJO": 100, "AMARILLO": 60, "GRIS": 30}.get(semaforos.get(p.proyecto_siexud_id), 0)
        mora = 0
        if p.estado_cartera in (EstadoCartera.PENDIENTE_REINTEGRO, EstadoCartera.ABONADO) and p.orden_pago_fecha:
            mora = (hoy - p.orden_pago_fecha).days
        factores["cartera"] = min(100, max(0, mora) / limite_cartera * 50)
        valor = float(p.valor_asegurado or 0)
        factores["valor"] = 100 * math.log1p(valor) / math.log1p(max_valor) if valor > 0 else 0
        factores["historial"] = 100 * max(tasa_corredor.get(p.corredor_id, 0), tasa_aseguradora.get(p.aseguradora_id, 0))

        puntaje = sum(factores[k] * pesos.get(k, 0) for k in factores) / total_pesos
        razones = []
        if dias < 0:
            razones.append(f"Vencida hace {-dias} días con el contrato en ejecución")
        elif dias <= 30:
            razones.append(f"Vence en {dias} días")
        if factores["cobertura"] >= 60:
            razones.append("El contrato no tiene la cobertura exigida")
        elif p.proyecto_siexud_id is None:
            razones.append("No está vinculada a un proyecto SIEXUD")
        if mora >= limite_cartera:
            razones.append(f"Reintegro pendiente hace {mora} días")
        if factores["historial"] >= 30:
            razones.append("El corredor/aseguradora tiene historial de pólizas vencidas")

        resultados.append({
            "poliza_id": p.id, "numero_poliza": p.numero_poliza, "tipo": p.tipo.value,
            "estado": p.estado.value, "dias_para_vencer": dias,
            "contratista": p.contratista.nombre_razon_social if p.contratista else None,
            "proyecto_siexud_id": p.proyecto_siexud_id,
            "proyecto": (f"{p.proyecto_siexud.numero_interno} — {p.proyecto_siexud.nombre[:80]}"
                         if p.proyecto_siexud else None),
            "valor_asegurado": valor,
            "puntaje": round(puntaje, 1), "nivel": _nivel(puntaje),
            "factores": {k: round(v, 1) for k, v in factores.items()},
            "razones": razones,
        })
    resultados.sort(key=lambda r: r["puntaje"], reverse=True)

    proyectos: dict[int, dict] = {}
    for r in resultados:
        pid = r["proyecto_siexud_id"]
        if pid is None:
            continue
        actual = proyectos.get(pid)
        if actual is None or r["puntaje"] > actual["puntaje"]:
            proyectos[pid] = {"proyecto_siexud_id": pid, "proyecto": r["proyecto"],
                              "puntaje": r["puntaje"], "nivel": r["nivel"],
                              "semaforo_cobertura": semaforos.get(pid), "poliza_mas_riesgosa": r["numero_poliza"]}
    ranking_proyectos = sorted(proyectos.values(), key=lambda x: x["puntaje"], reverse=True)

    return {
        "pesos": pesos,
        "polizas": resultados,
        "proyectos": ranking_proyectos,
        "distribucion": {n: sum(r["nivel"] == n for r in resultados) for n in ("CRITICO", "ALTO", "MEDIO", "BAJO")},
    }
