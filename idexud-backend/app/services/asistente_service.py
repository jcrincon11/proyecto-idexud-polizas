"""
Asistente de preguntas sobre las pólizas (X-04).

Diseño seguro: la IA NO escribe SQL ni ejecuta nada. Solo traduce la
pregunta a un "plan" con campos de una lista cerrada (estado, tipo, días
para vencer, texto, cartera, orden, límite). Este módulo valida el plan,
descarta cualquier valor fuera de la lista y lo ejecuta con una consulta fija
de solo lectura. Así funciona igual con Gemini que con un modelo pequeño en
Ollama, y una respuesta rara de la IA no puede tocar la base de datos.
"""

import re
import unicodedata
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.aseguradora import Aseguradora
from app.models.contratista import Contratista
from app.models.poliza import EstadoCartera, EstadoPoliza, Poliza, TipoPoliza
from app.services import ia_proveedores as prov

ESTADOS = [e.value for e in EstadoPoliza]
TIPOS = [t.value for t in TipoPoliza]
CARTERA = [c.value for c in EstadoCartera]
ACCIONES = ["listar", "contar", "sumar_valor"]
ORDENES = ["vencimiento", "valor", "reciente"]
LIMITE_MAX = 50

ESQUEMA_PLAN = {
    "type": "object",
    "properties": {
        "accion": {"type": "string", "enum": ACCIONES},
        "estado": {"type": "string", "enum": ["", *ESTADOS]},
        "tipo": {"type": "string", "enum": ["", *TIPOS]},
        "vence_en_dias": {"type": "integer"},
        "texto": {"type": "string"},
        "estado_cartera": {"type": "string", "enum": ["", *CARTERA]},
        "orden": {"type": "string", "enum": ORDENES},
        "limite": {"type": "integer"},
        "explicacion": {"type": "string"},
    },
    "required": ["accion", "estado", "tipo", "vence_en_dias", "texto", "estado_cartera",
                 "orden", "limite", "explicacion"],
    "additionalProperties": False,
}


def _instrucciones(hoy: date) -> str:
    return (
        f"Hoy es {hoy.isoformat()}. Eres el asistente del sistema de pólizas de IDEXUD (Universidad "
        "Distrital, Colombia). Convierte la pregunta del usuario en un plan de búsqueda de pólizas. "
        "No respondas la pregunta: solo llena el plan.\n"
        "- accion: listar (mostrar pólizas), contar (cuántas) o sumar_valor (cuánto suman).\n"
        f"- estado: uno de {', '.join(ESTADOS)}, o vacío. 'vigentes' = ACTIVA; 'por vencer' = POR_VENCER; "
        "'vencidas' = VENCIDA.\n"
        f"- tipo: uno de {', '.join(TIPOS)}, o vacío. 'cumplimiento' = CUMPLIMIENTO; "
        "'responsabilidad civil extracontractual' = RCE; 'salarios' = PAGO_SALARIOS.\n"
        "- vence_en_dias: si preguntan por lo que vence pronto, el número de días desde hoy "
        "('esta semana' = 7, 'este mes' = días que faltan para fin de mes, 'próximo mes' = 60). "
        "0 si no aplica.\n"
        "- texto: SOLO un nombre propio (aseguradora, contratista) o un número de póliza o contrato "
        "copiado de la pregunta; vacío en cualquier otro caso. Nunca pongas palabras como 'pólizas'.\n"
        f"- estado_cartera: uno de {', '.join(CARTERA)}, solo si preguntan por cartera o reintegros; "
        "si no, vacío.\n"
        "- orden: vencimiento (por defecto), valor (las de mayor valor) o reciente.\n"
        "- limite: cuántas mostrar (10 por defecto, máximo 50).\n"
        "- explicacion: una frase corta en español que diga qué se va a buscar."
    )


def _plano(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return " ".join(re.findall(r"[a-z0-9-]+", t))


# Palabras que describen la consulta, no un nombre: si el "texto" de búsqueda
# solo tiene estas, el modelo copió la pregunta y se descarta.
_GENERICAS = set(_plano(
    "poliza polizas de del la las los el en y con que cual cuales cuantas cuanto suman hay "
    "todas todos vigente vigentes vencida vencidas vence vencen vencer por activa activas "
    "cumplimiento rce calidad servicio pago salarios estabilidad obra correcto manejo "
    "responsabilidad civil extracontractual otro otras seguro seguros garantia garantias "
    "mes semana dias proximos pronto este esta valor contrato contratos"
).split())
_PALABRAS_CARTERA = ("cartera", "reintegr", "prima", "pagad", "pago", "abon", "recuper", "cobr")
# Señales en la pregunta que justifican cada acción y cada estado
_PALABRAS_ACCION = {"sumar_valor": ("suma", "total", "cuanto", "monto"),
                    "contar": ("cuantas", "cuantos", "numero de", "cantidad")}
_PALABRAS_TIPO = {"CUMPLIMIENTO": ("cumplimiento",), "RCE": ("rce", "extracontractual"),
                  "CALIDAD_SERVICIO": ("calidad",), "PAGO_SALARIOS": ("salari", "prestacion"),
                  "ESTABILIDAD_OBRA": ("estabilidad",), "CORRECTO_MANEJO": ("manejo", "anticipo"),
                  "RESPONSABILIDAD_CIVIL": ("responsabilidad civil",), "OTRO": ("otro tipo",)}
_PALABRAS_ESTADO = {"ACTIVA": ("vigent", "activ"), "POR_VENCER": ("por vencer", "proximas a vencer"),
                    "VENCIDA": ("vencid",), "RENOVADA": ("renovad",), "ANULADA": ("anulad",),
                    "BORRADOR": ("borrador",), "PENDIENTE_REVISION": ("revision",)}


def validar_plan(crudo: dict, pregunta: str = "") -> dict:
    """Deja solo valores permitidos; lo que no esté en la lista se descarta.

    Además corrige errores típicos de modelos pequeños (Ollama 3B): copiar la
    pregunta como texto de búsqueda, inventar nombres o filtros de cartera que
    nadie pidió, y combinar un plazo de vencimiento con un estado que lo
    contradice.
    """
    def elegir(valor, opciones, defecto=None):
        return valor if valor in opciones else defecto

    def entero(valor, minimo, maximo, defecto):
        try:
            return max(minimo, min(maximo, int(valor)))
        except (TypeError, ValueError):
            return defecto

    plano = _plano(pregunta)
    texto = str(crudo.get("texto") or "").strip()[:100]
    if texto and pregunta:
        palabras = _plano(texto).split()
        if _plano(texto) not in plano or all(w in _GENERICAS for w in palabras):
            texto = ""
    cartera = elegir(crudo.get("estado_cartera"), CARTERA)
    if cartera and pregunta and not any(w in plano for w in _PALABRAS_CARTERA):
        cartera = None
    vence = entero(crudo.get("vence_en_dias"), 0, 3650, 0) or None
    estado = elegir(crudo.get("estado"), ESTADOS)
    if estado and pregunta and not any(w in plano for w in _PALABRAS_ESTADO.get(estado, ())):
        estado = None
    tipo = elegir(crudo.get("tipo"), TIPOS)
    if tipo and pregunta and not any(w in plano for w in _PALABRAS_TIPO[tipo]):
        tipo = None
    accion = elegir(crudo.get("accion"), ACCIONES, "listar")
    if accion != "listar" and pregunta and not any(w in plano for w in _PALABRAS_ACCION[accion]):
        accion = "listar"
    if vence and estado != "VENCIDA":
        estado = None  # el plazo ya es el filtro; un estado "ACTIVA" excluiría las POR_VENCER

    return {
        "accion": accion,
        "estado": estado,
        "tipo": tipo,
        "vence_en_dias": vence,
        "texto": texto or None,
        "estado_cartera": cartera,
        "orden": elegir(crudo.get("orden"), ORDENES, "vencimiento"),
        "limite": entero(crudo.get("limite"), 1, LIMITE_MAX, 10),
        "explicacion": str(crudo.get("explicacion") or "").strip()[:300],
    }


async def ejecutar_plan(db: AsyncSession, plan: dict, hoy: date | None = None) -> dict:
    hoy = hoy or date.today()
    filtros = []
    if plan["estado"] == "ACTIVA":
        # "vigentes": para el usuario una póliza por vencer también está vigente
        filtros.append(Poliza.estado.in_([EstadoPoliza.ACTIVA, EstadoPoliza.POR_VENCER]))
    elif plan["estado"]:
        filtros.append(Poliza.estado == EstadoPoliza(plan["estado"]))
    if plan["tipo"]:
        filtros.append(Poliza.tipo == TipoPoliza(plan["tipo"]))
    if plan["vence_en_dias"]:
        filtros.append(Poliza.vigencia_hasta.between(hoy, hoy + timedelta(days=plan["vence_en_dias"])))
    if plan["estado_cartera"]:
        filtros.append(Poliza.estado_cartera == EstadoCartera(plan["estado_cartera"]))
    if plan["texto"]:
        t = f"%{plan['texto']}%"
        filtros.append(or_(
            Poliza.numero_poliza.ilike(t), Poliza.numero_contrato.ilike(t), Poliza.objeto_contrato.ilike(t),
            Aseguradora.nombre.ilike(t), Contratista.nombre_razon_social.ilike(t),
        ))

    base = (select(Poliza)
            .outerjoin(Aseguradora, Poliza.aseguradora_id == Aseguradora.id)
            .outerjoin(Contratista, Poliza.contratista_id == Contratista.id)
            .where(*filtros))
    ids = base.with_only_columns(Poliza.id).subquery()
    total, suma_asegurado, suma_prima = (await db.execute(
        select(func.count(Poliza.id), func.coalesce(func.sum(Poliza.valor_asegurado), 0),
               func.coalesce(func.sum(Poliza.valor_prima), 0)).where(Poliza.id.in_(select(ids)))
    )).one()

    orden = {
        "vencimiento": (Poliza.vigencia_hasta.asc(), Poliza.id.desc()),
        "valor": (Poliza.valor_asegurado.desc(), Poliza.id.desc()),
        "reciente": (Poliza.created_at.desc(), Poliza.id.desc()),
    }[plan["orden"]]
    polizas = (await db.execute(
        base.options(selectinload(Poliza.aseguradora), selectinload(Poliza.contratista))
        .order_by(*orden).limit(plan["limite"])
    )).scalars().all()

    filas = [{
        "id": p.id, "numero_poliza": p.numero_poliza, "tipo": p.tipo.value, "estado": p.estado.value,
        "vigencia_hasta": p.vigencia_hasta.isoformat(), "dias": (p.vigencia_hasta - hoy).days,
        "valor_asegurado": float(p.valor_asegurado or 0),
        "aseguradora": p.aseguradora.nombre if p.aseguradora else None,
        "contratista": p.contratista.nombre_razon_social if p.contratista else None,
    } for p in polizas]
    return {"total": total, "suma_valor_asegurado": float(Decimal(suma_asegurado)),
            "suma_prima": float(Decimal(suma_prima)), "filas": filas}


def _pesos(valor: float) -> str:
    return "$" + f"{valor:,.0f}".replace(",", ".")


def redactar(plan: dict, r: dict) -> str:
    """Respuesta en español armada con los datos reales (no la inventa la IA)."""
    n = r["total"]
    if n == 0:
        return "No encontré pólizas con esas condiciones."
    sujeto = "1 póliza" if n == 1 else f"{n} pólizas"
    if plan["accion"] == "sumar_valor":
        return f"{sujeto} suman {_pesos(r['suma_valor_asegurado'])} de valor asegurado y {_pesos(r['suma_prima'])} en primas."
    if plan["accion"] == "contar":
        return f"Hay {sujeto} con esas condiciones."
    extra = f" Muestro las primeras {len(r['filas'])}." if n > len(r["filas"]) else ""
    return f"Encontré {sujeto}.{extra}"


async def preguntar(db: AsyncSession, pregunta: str) -> dict:
    hoy = date.today()
    respuesta = await prov.generar_json(_instrucciones(hoy), pregunta, ESQUEMA_PLAN)
    plan = validar_plan(respuesta.datos, pregunta)
    resultado = await ejecutar_plan(db, plan, hoy)
    return {"pregunta": pregunta, "plan": plan, "respuesta": redactar(plan, resultado),
            "modelo": respuesta.modelo, **resultado}
