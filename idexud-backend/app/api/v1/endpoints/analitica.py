"""
Inteligencia del sistema: vinculación póliza↔proyecto, cobertura, riesgo,
simulador de prórroga, SECOP II, mapa, tablero ejecutivo, búsqueda global y
calendario de vencimientos.
"""

from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Annotated

from dateutil.relativedelta import relativedelta
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUser, get_db, require_roles
from app.models.aseguradora import Aseguradora
from app.models.cobertura import RequisitoCobertura
from app.models.contratista import Contratista
from app.models.corredor import Corredor
from app.models.poliza import EstadoCartera, EstadoPoliza, Poliza, TipoPoliza
from app.models.proyecto_siexud import ProyectoSiexud
from app.models.secop import ContratoSecop
from app.services import cobertura_service as cobertura
from app.services import emparejamiento as emp
from app.services import riesgo_service, secop_service

router = APIRouter()
DbSession = Annotated[AsyncSession, Depends(get_db)]
_VIVAS = (EstadoPoliza.ACTIVA, EstadoPoliza.POR_VENCER)


# ═════════════════════════════════════════════════════════════════════════════
# Vinculación póliza ↔ proyecto SIEXUD
# ═════════════════════════════════════════════════════════════════════════════

@router.get("/polizas/{poliza_id}/sugerencias-proyecto", tags=["Vinculación"])
async def sugerencias(poliza_id: int, db: DbSession):
    p = (await db.execute(select(Poliza).options(selectinload(Poliza.contratista))
                          .where(Poliza.id == poliza_id))).scalar_one_or_none()
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Póliza no encontrada.")
    candidatos = emp.mejores(p.numero_contrato, p.contratista.nombre_razon_social if p.contratista else None,
                             p.valor_contrato, await emp.cargar_proyectos(db))
    return {"vinculado_a": p.proyecto_siexud_id, "automatico": emp.es_automatico(candidatos),
            "candidatos": [c.como_dict() for c in candidatos]}


class Vinculo(BaseModel):
    proyecto_siexud_id: int | None


@router.put("/polizas/{poliza_id}/proyecto", tags=["Vinculación"],
            dependencies=[require_roles("PMO", "JURIDICA")])
async def vincular(poliza_id: int, cuerpo: Vinculo, db: DbSession, usuario: CurrentUser):
    p = await db.get(Poliza, poliza_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Póliza no encontrada.")
    if cuerpo.proyecto_siexud_id and await db.get(ProyectoSiexud, cuerpo.proyecto_siexud_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Proyecto no encontrado.")
    p.proyecto_siexud_id = cuerpo.proyecto_siexud_id
    p.modificado_por = usuario.email
    await db.commit()
    return {"poliza_id": p.id, "proyecto_siexud_id": p.proyecto_siexud_id}


@router.post("/admin/vincular-proyectos", tags=["Vinculación"], dependencies=[require_roles("ADMIN")])
async def vincular_todas(db: DbSession):
    """Vincula automáticamente las pólizas sin proyecto cuando la coincidencia es clara."""
    proyectos = await emp.cargar_proyectos(db)
    pendientes = (await db.execute(
        select(Poliza).options(selectinload(Poliza.contratista)).where(Poliza.proyecto_siexud_id.is_(None))
    )).scalars().all()
    vinculadas, sugeridas = 0, 0
    for p in pendientes:
        c = emp.mejores(p.numero_contrato, p.contratista.nombre_razon_social if p.contratista else None,
                        p.valor_contrato, proyectos, limite=2)
        if emp.es_automatico(c):
            p.proyecto_siexud_id = c[0].proyecto_id
            vinculadas += 1
        elif c:
            sugeridas += 1
    await db.commit()
    return {"revisadas": len(pendientes), "vinculadas": vinculadas, "con_sugerencia": sugeridas}


# ═════════════════════════════════════════════════════════════════════════════
# Cobertura
# ═════════════════════════════════════════════════════════════════════════════

@router.get("/cobertura", tags=["Cobertura"], summary="Semáforo de cobertura por contrato")
async def cobertura_general(db: DbSession):
    evaluaciones = await cobertura.evaluar_todos(db)
    conteo = defaultdict(int)
    for e in evaluaciones:
        conteo[e.semaforo] += 1
    return {"resumen": dict(conteo), "proyectos": [e.como_dict() for e in evaluaciones]}


@router.get("/proyectos/{proyecto_id}/cobertura", tags=["Cobertura"])
async def cobertura_proyecto(proyecto_id: int, db: DbSession):
    e = await cobertura.evaluar_proyecto(db, proyecto_id)
    if e is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Proyecto no encontrado.")
    return e.como_dict()


class RequisitoEntrada(BaseModel):
    tipo: TipoPoliza
    porcentaje_valor: Decimal = Field(gt=0, le=100)
    meses_posteriores: int = Field(ge=0, le=120)
    fuente: str | None = Field(default=None, max_length=200)


@router.put("/proyectos/{proyecto_id}/requisitos", tags=["Cobertura"],
            dependencies=[require_roles("JURIDICA")])
async def definir_requisitos(proyecto_id: int, requisitos: list[RequisitoEntrada], db: DbSession):
    """Reemplaza los amparos exigidos por el contrato. Lista vacía = usar los de Configuración."""
    if await db.get(ProyectoSiexud, proyecto_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Proyecto no encontrado.")
    if len({r.tipo for r in requisitos}) != len(requisitos):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Hay tipos de amparo repetidos.")
    await db.execute(delete(RequisitoCobertura).where(RequisitoCobertura.proyecto_siexud_id == proyecto_id))
    for r in requisitos:
        db.add(RequisitoCobertura(proyecto_siexud_id=proyecto_id, **r.model_dump()))
    await db.commit()
    return (await cobertura.evaluar_proyecto(db, proyecto_id)).como_dict()


# ═════════════════════════════════════════════════════════════════════════════
# Simulador de prórroga
# ═════════════════════════════════════════════════════════════════════════════

class Simulacion(BaseModel):
    proyecto_id: int
    meses_prorroga: int = Field(default=0, ge=0, le=120)
    nueva_fecha_fin: date | None = None
    valor_adicion: Decimal = Field(default=Decimal("0"), ge=0)


@router.post("/simulador/prorroga", tags=["Simulador"], summary="¿Qué pólizas hay que ampliar?")
async def simular_prorroga(datos: Simulacion, db: DbSession):
    proyecto = await db.get(ProyectoSiexud, datos.proyecto_id)
    if proyecto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Proyecto no encontrado.")
    fin_actual = proyecto.fecha_fin_vigente
    if datos.nueva_fecha_fin:
        nuevo_fin = datos.nueva_fecha_fin
    elif fin_actual:
        nuevo_fin = fin_actual + relativedelta(months=datos.meses_prorroga)
    else:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            "El proyecto no tiene fecha de fin: indique la nueva fecha.")
    nuevo_valor = (proyecto.valor_vigente or Decimal("0")) + datos.valor_adicion
    polizas = list((await db.execute(
        select(Poliza).options(selectinload(Poliza.corredor), selectinload(Poliza.aseguradora))
        .where(Poliza.proyecto_siexud_id == proyecto.id)
    )).scalars().all())
    requisitos = await cobertura.requisitos_de(db, proyecto.id)
    antes = cobertura.evaluar(proyecto, requisitos, polizas)
    despues = cobertura.evaluar(proyecto, requisitos, polizas, valor_contrato=nuevo_valor, fin_contrato=nuevo_fin)

    ajustes = []
    for amparo in despues.amparos:
        del_tipo = [p for p in polizas if p.tipo.value == amparo.tipo and p.estado not in
                    (EstadoPoliza.ANULADA, EstadoPoliza.RENOVADA)]
        if not del_tipo:
            ajustes.append({"tipo": amparo.tipo, "accion": "EXPEDIR",
                            "detalle": f"Expedir póliza de {amparo.tipo.replace('_', ' ').lower()} por "
                                       f"${(amparo.valor_requerido or 0):,.0f} hasta "
                                       f"{amparo.vigencia_requerida_hasta}".replace(",", ".")})
            continue
        principal = max(del_tipo, key=lambda p: p.vigencia_hasta)
        requerido_hasta = date.fromisoformat(amparo.vigencia_requerida_hasta) if amparo.vigencia_requerida_hasta else None
        faltante = max(0.0, (amparo.valor_requerido or 0) - amparo.valor_cubierto)
        if (requerido_hasta and principal.vigencia_hasta < requerido_hasta) or faltante > 1:
            partes = []
            if requerido_hasta and principal.vigencia_hasta < requerido_hasta:
                partes.append(f"prorrogar vigencia del {principal.vigencia_hasta:%d/%m/%Y} al {requerido_hasta:%d/%m/%Y}")
            if faltante > 1:
                partes.append(f"adicionar ${faltante:,.0f} al valor asegurado".replace(",", "."))
            ajustes.append({
                "tipo": amparo.tipo, "accion": "ANEXO", "poliza_id": principal.id,
                "numero_poliza": principal.numero_poliza,
                "aseguradora": principal.aseguradora.nombre if principal.aseguradora else None,
                "corredor": principal.corredor.empresa if principal.corredor else None,
                "corredor_email": principal.corredor.email_principal if principal.corredor else None,
                "nueva_vigencia_hasta": requerido_hasta.isoformat() if requerido_hasta else None,
                "valor_a_adicionar": round(faltante, 2),
                "detalle": "; ".join(partes).capitalize() + ".",
            })

    texto = None
    if ajustes:
        lineas = [f"- Póliza {a.get('numero_poliza', '(nueva)')}: {a['detalle']}" for a in ajustes]
        texto = (
            f"Buen día,\n\nEl contrato {proyecto.numero_externo or proyecto.numero_interno} "
            f"({proyecto.entidad_contratante or ''}) se prorroga hasta el {nuevo_fin:%d/%m/%Y}"
            + (f" con una adición de ${float(datos.valor_adicion):,.0f}".replace(",", ".") if datos.valor_adicion else "")
            + ". Solicitamos expedir los siguientes anexos:\n\n" + "\n".join(lineas)
            + "\n\nQuedamos atentos.\nIDEXUD — Universidad Distrital"
        )
    return {
        "proyecto_id": proyecto.id,
        "escenario": {"fin_actual": fin_actual.isoformat() if fin_actual else None, "nuevo_fin": nuevo_fin.isoformat(),
                      "valor_actual": float(proyecto.valor_vigente or 0), "nuevo_valor": float(nuevo_valor)},
        "semaforo_antes": antes.semaforo, "semaforo_despues": despues.semaforo,
        "amparos_despues": [a.__dict__ for a in despues.amparos],
        "ajustes": ajustes, "texto_solicitud": texto,
    }


# ═════════════════════════════════════════════════════════════════════════════
# Riesgo
# ═════════════════════════════════════════════════════════════════════════════

@router.get("/riesgo", tags=["Riesgo"], summary="Índice de riesgo por póliza y por proyecto")
async def riesgo(db: DbSession, limite: Annotated[int, Query(ge=1, le=500)] = 50):
    datos = await riesgo_service.calcular(db)
    datos["polizas"] = datos["polizas"][:limite]
    datos["proyectos"] = datos["proyectos"][:limite]
    return datos


# ═════════════════════════════════════════════════════════════════════════════
# SECOP II
# ═════════════════════════════════════════════════════════════════════════════

@router.post("/secop/sincronizar", tags=["SECOP II"], dependencies=[require_roles("ADMIN", "PMO")])
async def secop_sincronizar(db: DbSession):
    try:
        return await secop_service.sincronizar_secop(db)
    except Exception as exc:  # noqa: BLE001 — error de red con datos.gov.co
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"No se pudo consultar SECOP II: {exc}")


@router.get("/secop/hallazgos", tags=["SECOP II"], summary="Diferencias SECOP II vs SIEXUD y pólizas")
async def secop_hallazgos(db: DbSession):
    items = await secop_service.hallazgos(db)
    ultima = (await db.execute(select(func.max(ContratoSecop.sincronizado_at)))).scalar_one()
    total = (await db.execute(select(func.count()).select_from(ContratoSecop))).scalar_one()
    emparejados = (await db.execute(
        select(func.count()).select_from(ContratoSecop).where(ContratoSecop.proyecto_siexud_id.is_not(None))
    )).scalar_one()
    conteo = defaultdict(int)
    for h in items:
        conteo[h["tipo"]] += 1
    return {"ultima_sincronizacion": ultima.isoformat() if ultima else None, "contratos_secop": total,
            "emparejados": emparejados, "por_tipo": dict(conteo), "hallazgos": items}


@router.get("/proyectos/{proyecto_id}/secop", tags=["SECOP II"])
async def secop_de_proyecto(proyecto_id: int, db: DbSession):
    contratos = (await db.execute(
        select(ContratoSecop).where(ContratoSecop.proyecto_siexud_id == proyecto_id)
    )).scalars().all()
    return [{c: getattr(x, c) for c in ("id_contrato", "referencia", "nombre_entidad", "departamento", "ciudad",
                                         "estado", "valor", "fecha_inicio", "fecha_fin", "dias_adicionados",
                                         "url", "puntaje_emparejamiento")} for x in contratos]


# ═════════════════════════════════════════════════════════════════════════════
# Mapa por departamento
# ═════════════════════════════════════════════════════════════════════════════

@router.get("/mapa/departamentos", tags=["Mapa"])
async def mapa(db: DbSession):
    """Contratos de la UD por departamento (SECOP II) y riesgo de sus pólizas."""
    filas = (await db.execute(
        select(ContratoSecop.departamento, func.count(), func.coalesce(func.sum(ContratoSecop.valor), 0),
               func.count(ContratoSecop.proyecto_siexud_id))
        .group_by(ContratoSecop.departamento)
    )).all()
    riesgo_datos = await riesgo_service.calcular(db)
    proyecto_depto = dict((await db.execute(
        select(ContratoSecop.proyecto_siexud_id, ContratoSecop.departamento)
        .where(ContratoSecop.proyecto_siexud_id.is_not(None))
    )).all())
    polizas_depto, riesgo_depto = defaultdict(int), defaultdict(float)
    for r in riesgo_datos["polizas"]:
        depto = proyecto_depto.get(r["proyecto_siexud_id"])
        if depto:
            polizas_depto[depto] += 1
            riesgo_depto[depto] = max(riesgo_depto[depto], r["puntaje"])
    return [
        {"departamento": d or "No definido", "contratos": n, "valor_total": float(v), "emparejados_siexud": e,
         "polizas_activas": polizas_depto.get(d, 0), "riesgo_maximo": round(riesgo_depto.get(d, 0), 1)}
        for d, n, v, e in sorted(filas, key=lambda f: -f[1])
    ]


# ═════════════════════════════════════════════════════════════════════════════
# Tablero ejecutivo
# ═════════════════════════════════════════════════════════════════════════════

@router.get("/dashboard/ejecutivo", tags=["Tablero"])
async def tablero(db: DbSession):
    hoy = date.today()
    polizas = (await db.execute(
        select(Poliza).options(selectinload(Poliza.aseguradora), selectinload(Poliza.corredor))
    )).scalars().all()
    vivas = [p for p in polizas if p.estado in _VIVAS]

    def vencen_en(dias):
        return sum(1 for p in vivas if 0 <= (p.vigencia_hasta - hoy).days <= dias)

    pendientes = [p for p in polizas if p.estado_cartera in (EstadoCartera.PENDIENTE_REINTEGRO, EstadoCartera.ABONADO)]
    evaluaciones = await cobertura.evaluar_todos(db)
    verdes = sum(1 for e in evaluaciones if e.semaforo == "VERDE")

    meses = []
    for i in range(12):
        inicio = (hoy.replace(day=1) + relativedelta(months=i))
        fin = inicio + relativedelta(months=1)
        del_mes = [p for p in vivas if inicio <= p.vigencia_hasta < fin]
        meses.append({"mes": inicio.strftime("%Y-%m"), "polizas": len(del_mes),
                      "valor": float(sum(p.valor_asegurado or 0 for p in del_mes))})

    tramos = {"0-30": 0, "31-60": 0, "61-90": 0, "+90": 0, "sin_fecha": 0}
    valor_tramos = dict.fromkeys(tramos, 0.0)
    for p in pendientes:
        if not p.orden_pago_fecha:
            t = "sin_fecha"
        else:
            d = (hoy - p.orden_pago_fecha).days
            t = "0-30" if d <= 30 else "31-60" if d <= 60 else "61-90" if d <= 90 else "+90"
        tramos[t] += 1
        valor_tramos[t] += float(p.valor_prima or 0)

    def agrupar(clave, etiqueta):
        grupos = defaultdict(lambda: {"polizas": 0, "valor": 0.0})
        for p in vivas:
            k = etiqueta(p) if clave(p) is not None else "Sin asignar"
            grupos[k]["polizas"] += 1
            grupos[k]["valor"] += float(p.valor_asegurado or 0)
        return sorted(({"nombre": k, **v} for k, v in grupos.items()), key=lambda x: -x["valor"])[:10]

    return {
        "kpis": {
            "polizas_vigentes": len(vivas),
            "valor_asegurado_vigente": float(sum(p.valor_asegurado or 0 for p in vivas)),
            "primas_vigentes": float(sum(p.valor_prima or 0 for p in vivas)),
            "cartera_pendiente": float(sum(p.valor_prima or 0 for p in pendientes)),
            "polizas_cartera_pendiente": len(pendientes),
            "vencen_30": vencen_en(30), "vencen_60": vencen_en(60), "vencen_90": vencen_en(90),
            "vencidas": sum(1 for p in polizas if p.estado == EstadoPoliza.VENCIDA),
            "proyectos_evaluados": len(evaluaciones),
            "proyectos_cubiertos_pct": round(100 * verdes / len(evaluaciones), 1) if evaluaciones else None,
            "polizas_sin_proyecto": sum(1 for p in vivas if p.proyecto_siexud_id is None),
        },
        "vencimientos_por_mes": meses,
        "antiguedad_cartera": [{"tramo": k, "polizas": v, "valor": valor_tramos[k]} for k, v in tramos.items()],
        "por_aseguradora": agrupar(lambda p: p.aseguradora_id, lambda p: p.aseguradora.nombre),
        "por_corredor": agrupar(lambda p: p.corredor_id, lambda p: p.corredor.empresa),
        "por_tipo": agrupar(lambda p: p.tipo, lambda p: p.tipo.value),
        "calendario": [
            {"poliza_id": p.id, "numero_poliza": p.numero_poliza, "fecha": p.vigencia_hasta.isoformat(),
             "tipo": p.tipo.value, "dias": (p.vigencia_hasta - hoy).days}
            for p in sorted(vivas, key=lambda p: p.vigencia_hasta) if (p.vigencia_hasta - hoy).days <= 120
        ],
    }


# ═════════════════════════════════════════════════════════════════════════════
# Búsqueda global
# ═════════════════════════════════════════════════════════════════════════════

@router.get("/buscar", tags=["Búsqueda"], summary="Buscar en todo el sistema (Ctrl+K)")
async def buscar(db: DbSession, q: Annotated[str, Query(min_length=2, max_length=100)]):
    patron = f"%{q.strip()}%"

    def ilike(col):
        return func.unaccent(col).ilike(func.unaccent(patron))

    polizas = (await db.execute(
        select(Poliza.id, Poliza.numero_poliza, Poliza.numero_contrato, Poliza.estado, Contratista.nombre_razon_social)
        .join(Contratista, Contratista.id == Poliza.contratista_id)
        .where(or_(ilike(Poliza.numero_poliza), ilike(Poliza.numero_contrato),
                   ilike(Contratista.nombre_razon_social), ilike(Contratista.numero_identificacion)))
        .limit(8)
    )).all()
    proyectos = (await db.execute(
        select(ProyectoSiexud.id, ProyectoSiexud.numero_interno, ProyectoSiexud.numero_externo,
               ProyectoSiexud.nombre, ProyectoSiexud.entidad_contratante)
        .where(or_(ilike(ProyectoSiexud.nombre), ilike(ProyectoSiexud.numero_externo),
                   ilike(ProyectoSiexud.entidad_contratante),
                   func.cast(ProyectoSiexud.numero_interno, ProyectoSiexud.nombre.type).ilike(patron)))
        .order_by(func.similarity(func.unaccent(ProyectoSiexud.nombre), func.unaccent(q)).desc())
        .limit(6)
    )).all()
    corredores = (await db.execute(
        select(Corredor.id, Corredor.empresa, Corredor.nombre_corredor)
        .where(or_(ilike(Corredor.empresa), ilike(Corredor.nombre_corredor))).limit(4)
    )).all()
    aseguradoras = (await db.execute(
        select(Aseguradora.id, Aseguradora.nombre).where(or_(ilike(Aseguradora.nombre), ilike(Aseguradora.nit))).limit(4)
    )).all()
    return {
        "polizas": [{"id": r.id, "titulo": r.numero_poliza, "subtitulo": f"{r.nombre_razon_social} · {r.numero_contrato or ''}",
                     "estado": r.estado.value, "ruta": f"/polizas/{r.id}"} for r in polizas],
        "proyectos": [{"id": r.id, "titulo": f"{r.numero_interno} · {r.numero_externo or ''}",
                       "subtitulo": f"{(r.entidad_contratante or '')[:60]} — {r.nombre[:80]}",
                       "ruta": f"/proyectos?id={r.id}"} for r in proyectos],
        "corredores": [{"id": r.id, "titulo": r.empresa, "subtitulo": r.nombre_corredor, "ruta": "/corredores"} for r in corredores],
        "aseguradoras": [{"id": r.id, "titulo": r.nombre, "subtitulo": "Aseguradora", "ruta": "/aseguradoras"} for r in aseguradoras],
    }


# ═════════════════════════════════════════════════════════════════════════════
# Calendario (.ics)
# ═════════════════════════════════════════════════════════════════════════════

def _ics_texto(t: str) -> str:
    return t.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _evento_ics(p: Poliza, url_base: str) -> list[str]:
    fin = p.vigencia_hasta
    contratista = p.contratista.nombre_razon_social if p.contratista else ""
    contrato = p.numero_contrato or "s/n"
    return [
        "BEGIN:VEVENT",
        f"UID:poliza-{p.id}-{fin:%Y%m%d}@idexud",
        f"DTSTAMP:{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}",
        f"DTSTART;VALUE=DATE:{fin:%Y%m%d}",
        f"DTEND;VALUE=DATE:{fin + relativedelta(days=1):%Y%m%d}",
        f"SUMMARY:{_ics_texto(f'Vence póliza {p.numero_poliza}')}",
        f"DESCRIPTION:{_ics_texto(f'{p.tipo.value} — {contratista}. Contrato: {contrato}')}",
        f"URL:{url_base}/polizas/{p.id}",
        "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:-P7D", f"DESCRIPTION:{_ics_texto('Vence en 7 días')}", "END:VALARM",
        "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:-P1D", f"DESCRIPTION:{_ics_texto('Vence mañana')}", "END:VALARM",
        "END:VEVENT",
    ]


@router.get("/calendario/vencimientos.ics", tags=["Calendario"], summary="Vencimientos para Google/Outlook")
async def calendario(db: DbSession, poliza_id: int | None = None):
    from app.core.config import settings

    consulta = select(Poliza).options(selectinload(Poliza.contratista))
    consulta = consulta.where(Poliza.id == poliza_id) if poliza_id else consulta.where(Poliza.estado.in_(_VIVAS))
    polizas = (await db.execute(consulta)).scalars().all()
    lineas = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//IDEXUD//Polizas//ES", "CALSCALE:GREGORIAN",
              "X-WR-CALNAME:Vencimientos de pólizas IDEXUD", "X-WR-TIMEZONE:America/Bogota"]
    for p in polizas:
        lineas += _evento_ics(p, settings.FRONTEND_URL.rstrip("/"))
    lineas.append("END:VCALENDAR")
    nombre = f"poliza-{poliza_id}.ics" if poliza_id else "vencimientos-idexud.ics"
    return Response("\r\n".join(lineas) + "\r\n", media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})
