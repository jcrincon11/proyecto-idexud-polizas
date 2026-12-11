"""
Validador de cobertura: ¿las pólizas de cada contrato cubren lo que el contrato exige?

Para cada proyecto SIEXUD con pólizas vinculadas (o con requisitos propios):
  requisito = tipo de amparo + % del valor vigente + meses después del fin del contrato
  cubierto  = suma del valor asegurado y vigencia máxima de las pólizas de ese tipo

Semáforo:
  VERDE     cubre valor y vigencia
  AMARILLO  existe la póliza pero cubre menos valor o menos tiempo
  ROJO      no hay póliza vigente de ese tipo
  GRIS      no se puede evaluar (el proyecto no tiene valor o fecha de fin)
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from dateutil.relativedelta import relativedelta
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cobertura import RequisitoCobertura
from app.models.poliza import EstadoPoliza, Poliza
from app.models.proyecto_siexud import ProyectoSiexud
from app.services import configuracion_service as config

ORDEN = {"ROJO": 3, "AMARILLO": 2, "GRIS": 1, "VERDE": 0}
_VIGENTES = (EstadoPoliza.ACTIVA, EstadoPoliza.POR_VENCER, EstadoPoliza.VENCIDA,
             EstadoPoliza.PENDIENTE_REVISION)


@dataclass
class Requisito:
    tipo: str
    porcentaje_valor: float
    meses_posteriores: int
    propio: bool  # True si es del proyecto; False si viene de Configuración


@dataclass
class EvaluacionAmparo:
    tipo: str
    semaforo: str
    porcentaje_valor: float
    meses_posteriores: int
    requisito_propio: bool
    valor_requerido: float | None
    valor_cubierto: float
    vigencia_requerida_hasta: str | None
    vigencia_cubierta_hasta: str | None
    polizas: list[dict]
    problemas: list[str] = field(default_factory=list)


@dataclass
class EvaluacionProyecto:
    proyecto_id: int
    numero_interno: int
    numero_externo: str | None
    nombre: str
    entidad: str | None
    estado: str | None
    valor_vigente: float | None
    fecha_fin_vigente: str | None
    semaforo: str
    amparos: list[EvaluacionAmparo]

    def como_dict(self) -> dict:
        d = self.__dict__.copy()
        d["amparos"] = [a.__dict__ for a in self.amparos]
        return d


async def requisitos_de(db: AsyncSession, proyecto_id: int) -> list[Requisito]:
    propios = (await db.execute(
        select(RequisitoCobertura).where(RequisitoCobertura.proyecto_siexud_id == proyecto_id)
    )).scalars().all()
    if propios:
        return [Requisito(r.tipo.value, float(r.porcentaje_valor), r.meses_posteriores, True) for r in propios]
    return [
        Requisito(r["tipo"], float(r["porcentaje_valor"]), int(r["meses_posteriores"]), False)
        for r in await config.obtener(db, "requisitos_cobertura_defecto")
    ]


def evaluar(proyecto: ProyectoSiexud, requisitos: list[Requisito], polizas: list[Poliza],
            valor_contrato: Decimal | None = None, fin_contrato: date | None = None) -> EvaluacionProyecto:
    """Evalúa un proyecto. valor_contrato/fin_contrato permiten simular una prórroga."""
    valor = valor_contrato if valor_contrato is not None else proyecto.valor_vigente
    fin = fin_contrato or proyecto.fecha_fin_vigente
    amparos = []
    for req in requisitos:
        del_tipo = [p for p in polizas if p.tipo.value == req.tipo and p.estado in _VIGENTES]
        cubierto = sum(float(p.valor_asegurado or 0) for p in del_tipo)
        hasta = max((p.vigencia_hasta for p in del_tipo), default=None)
        requerido = float(valor) * req.porcentaje_valor / 100 if valor and float(valor) > 0 else None
        requerido_hasta = fin + relativedelta(months=req.meses_posteriores) if fin else None

        problemas = []
        if not del_tipo:
            semaforo = "ROJO"
            problemas.append(f"No hay póliza de {req.tipo.replace('_', ' ').lower()}.")
        else:
            semaforo = "VERDE"
            if requerido is None or requerido_hasta is None:
                semaforo = "GRIS"
                problemas.append("El proyecto no tiene valor o fecha de fin en SIEXUD; no se puede validar.")
            if requerido is not None and cubierto + 1 < requerido:
                semaforo = "AMARILLO"
                problemas.append(
                    f"Cubre ${cubierto:,.0f} de ${requerido:,.0f} requeridos "
                    f"({cubierto / requerido:.0%}).".replace(",", ".")
                )
            if requerido_hasta is not None and hasta < requerido_hasta:
                semaforo = "AMARILLO"
                problemas.append(
                    f"Vigente hasta {hasta:%d/%m/%Y}; debe cubrir hasta {requerido_hasta:%d/%m/%Y}."
                )
        amparos.append(EvaluacionAmparo(
            tipo=req.tipo, semaforo=semaforo, porcentaje_valor=req.porcentaje_valor,
            meses_posteriores=req.meses_posteriores, requisito_propio=req.propio,
            valor_requerido=requerido, valor_cubierto=cubierto,
            vigencia_requerida_hasta=requerido_hasta.isoformat() if requerido_hasta else None,
            vigencia_cubierta_hasta=hasta.isoformat() if hasta else None,
            polizas=[{"id": p.id, "numero_poliza": p.numero_poliza, "estado": p.estado.value,
                      "valor_asegurado": float(p.valor_asegurado or 0),
                      "vigencia_hasta": p.vigencia_hasta.isoformat()} for p in del_tipo],
            problemas=problemas,
        ))
    semaforo = max((a.semaforo for a in amparos), key=ORDEN.get, default="GRIS")
    return EvaluacionProyecto(
        proyecto_id=proyecto.id, numero_interno=proyecto.numero_interno,
        numero_externo=proyecto.numero_externo, nombre=proyecto.nombre[:200],
        entidad=proyecto.entidad_contratante, estado=proyecto.estado,
        valor_vigente=float(valor) if valor is not None else None,
        fecha_fin_vigente=fin.isoformat() if fin else None,
        semaforo=semaforo, amparos=amparos,
    )


async def evaluar_proyecto(db: AsyncSession, proyecto_id: int) -> EvaluacionProyecto | None:
    proyecto = await db.get(ProyectoSiexud, proyecto_id)
    if proyecto is None:
        return None
    polizas = (await db.execute(select(Poliza).where(Poliza.proyecto_siexud_id == proyecto_id))).scalars().all()
    return evaluar(proyecto, await requisitos_de(db, proyecto_id), list(polizas))


async def evaluar_todos(db: AsyncSession) -> list[EvaluacionProyecto]:
    polizas = (await db.execute(select(Poliza).where(Poliza.proyecto_siexud_id.is_not(None)))).scalars().all()
    por_proyecto: dict[int, list[Poliza]] = {}
    for p in polizas:
        por_proyecto.setdefault(p.proyecto_siexud_id, []).append(p)
    con_requisitos = set((await db.execute(select(RequisitoCobertura.proyecto_siexud_id).distinct())).scalars())
    ids = set(por_proyecto) | con_requisitos
    if not ids:
        return []
    proyectos = (await db.execute(select(ProyectoSiexud).where(ProyectoSiexud.id.in_(ids)))).scalars().all()
    resultado = []
    for proy in proyectos:
        resultado.append(evaluar(proy, await requisitos_de(db, proy.id), por_proyecto.get(proy.id, [])))
    resultado.sort(key=lambda e: (-ORDEN[e.semaforo], e.numero_interno))
    return resultado
