"""
Emparejamiento por puntaje entre registros que no comparten una llave común:

  póliza (numero_contrato texto libre + contratista)  →  proyecto SIEXUD
  contrato SECOP II (referencia + entidad)            →  proyecto SIEXUD

Puntaje 0-100, con las razones que lo explican:
  - número de contrato que coincide con el número externo del proyecto  (hasta 45)
  - número que aparece en el nombre/objeto del proyecto                 (15)
  - año del contrato = año del proyecto                                 (15)
  - similitud del nombre de la entidad                                  (hasta 25)
  - bonus por valor del contrato parecido (±5 %)                        (10)

Se vincula automáticamente solo si el mejor candidato supera UMBRAL_AUTO y le
saca MARGEN_AUTO puntos al segundo; si no, queda como sugerencia para que una
persona confirme.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal
from difflib import SequenceMatcher

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.proyecto_siexud import ProyectoSiexud

UMBRAL_AUTO = 70
MARGEN_AUTO = 15

_PALABRAS_VACIAS = {
    "de", "del", "la", "las", "el", "los", "y", "e", "en", "para", "por", "no", "n", "nro",
    "contrato", "convenio", "interadministrativo", "interadminitrativo", "ineradministrativo",
    "municipal", "municipio", "alcaldia", "secretaria", "distrital", "instituto", "nacional",
    "ministerio", "fondo", "desarrollo", "local", "s", "a", "sas", "ltda", "ci", "cd", "cint",
}


def normalizar(texto: str | None) -> str:
    if not texto:
        return ""
    texto = texto.replace("ï¿½", "").replace("Â", "")
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", sin_tildes.lower()).strip()


def numeros(texto: str | None) -> tuple[set[str], set[int]]:
    """(números principales sin ceros a la izquierda, años 1990-2039)."""
    principales, anios = set(), set()
    for n in re.findall(r"\d+", texto or ""):
        valor = int(n)
        if len(n) == 4 and 1990 <= valor <= 2039:
            anios.add(valor)
        elif valor > 0:
            principales.add(str(valor))
    return principales, anios


def _tokens(texto: str) -> set[str]:
    return {t for t in normalizar(texto).split() if t not in _PALABRAS_VACIAS and len(t) > 2 and not t.isdigit()}


def similitud_entidad(a: str | None, b: str | None) -> float:
    ta, tb = _tokens(a or ""), _tokens(b or "")
    if not ta or not tb:
        return 0.0
    jaccard = len(ta & tb) / len(ta | tb)
    secuencia = SequenceMatcher(None, " ".join(sorted(ta)), " ".join(sorted(tb))).ratio()
    contenido = len(ta & tb) / min(len(ta), len(tb))
    return max(jaccard, secuencia * 0.9, contenido * 0.95)


@dataclass
class Candidato:
    proyecto_id: int
    numero_interno: int
    numero_externo: str | None
    nombre: str
    entidad: str | None
    anio: int | None
    puntaje: int
    razones: list[str] = field(default_factory=list)

    def como_dict(self) -> dict:
        return self.__dict__.copy()


@dataclass
class _Proy:
    id: int
    numero_interno: int
    numero_externo: str | None
    nombre: str
    entidad: str | None
    anio: int | None
    valor: Decimal | None
    nums_externo: set[str]
    anios_externo: set[int]
    nums_nombre: set[str]


async def cargar_proyectos(db: AsyncSession) -> list[_Proy]:
    filas = (await db.execute(select(
        ProyectoSiexud.id, ProyectoSiexud.numero_interno, ProyectoSiexud.numero_externo,
        ProyectoSiexud.nombre, ProyectoSiexud.entidad_contratante, ProyectoSiexud.anio,
        ProyectoSiexud.valor_vigente,
    ))).all()
    proyectos = []
    for f in filas:
        nums_ext, anios_ext = numeros(f.numero_externo)
        nums_nom, _ = numeros(f.nombre)
        proyectos.append(_Proy(f.id, f.numero_interno, f.numero_externo, f.nombre, f.entidad_contratante,
                               f.anio, f.valor_vigente, nums_ext, anios_ext, nums_nom))
    return proyectos


def puntuar(numero_texto: str | None, entidad: str | None, valor: Decimal | float | None,
            p: _Proy) -> tuple[int, list[str]]:
    nums, anios = numeros(numero_texto)
    puntaje, razones = 0, []

    comunes = nums & p.nums_externo
    if comunes:
        # Coincidencia más fuerte si el número es "largo" (menos probable por azar)
        fuerza = 45 if max(len(n) for n in comunes) >= 3 else 30
        puntaje += fuerza
        razones.append(f"N.º de contrato {', '.join(sorted(comunes))} coincide con «{p.numero_externo}»")
    elif nums & p.nums_nombre:
        puntaje += 15
        razones.append("El número del contrato aparece en el nombre del proyecto")

    if anios and (p.anio in anios or anios & p.anios_externo):
        puntaje += 15
        razones.append(f"Mismo año ({', '.join(map(str, sorted(anios)))})")

    sim = similitud_entidad(entidad, p.entidad)
    if sim >= 0.35:
        puntaje += round(25 * sim)
        razones.append(f"Entidad similar ({round(sim * 100)} %)")

    if valor and p.valor and float(p.valor) > 0:
        diferencia = abs(float(valor) - float(p.valor)) / float(p.valor)
        if diferencia <= 0.05:
            puntaje += 10
            razones.append("Valor del contrato coincide (±5 %)")

    return min(puntaje, 100), razones


def mejores(numero_texto: str | None, entidad: str | None, valor, proyectos: list[_Proy],
            limite: int = 5) -> list[Candidato]:
    resultados = []
    for p in proyectos:
        puntaje, razones = puntuar(numero_texto, entidad, valor, p)
        if puntaje >= 30:
            resultados.append(Candidato(p.id, p.numero_interno, p.numero_externo, p.nombre[:200],
                                        p.entidad, p.anio, puntaje, razones))
    resultados.sort(key=lambda c: c.puntaje, reverse=True)
    return resultados[:limite]


def es_automatico(candidatos: list[Candidato]) -> bool:
    if not candidatos or candidatos[0].puntaje < UMBRAL_AUTO:
        return False
    segundo = candidatos[1].puntaje if len(candidatos) > 1 else 0
    return candidatos[0].puntaje - segundo >= MARGEN_AUTO
