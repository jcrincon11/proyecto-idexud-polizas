"""
Lectura automática del PDF de una póliza con Claude (N-07).

Se envía el PDF a la API de Claude con salida estructurada (JSON Schema): el
modelo devuelve cada campo del formulario junto con el fragmento literal del
PDF del que lo sacó ("evidencia"), para que la persona pueda verificarlo.

Nada se guarda aquí: el endpoint devuelve una propuesta y el usuario la revisa
y confirma en el formulario de la póliza.
"""

import base64
import json
import logging
from dataclasses import dataclass
from difflib import SequenceMatcher

import anthropic

from app.core.config import settings

logger = logging.getLogger("idexud.ia")

TIPOS = ["CUMPLIMIENTO", "RCE", "CALIDAD_SERVICIO", "PAGO_SALARIOS", "ESTABILIDAD_OBRA",
         "CORRECTO_MANEJO", "RESPONSABILIDAD_CIVIL", "OTRO"]

CAMPOS_TEXTO = {
    "numero_poliza": "Número de la póliza tal como aparece.",
    "aseguradora": "Razón social de la compañía de seguros que expide.",
    "aseguradora_nit": "NIT de la aseguradora, solo dígitos y guion si lo tiene.",
    "tomador": "Tomador / afianzado (normalmente la Universidad Distrital o el contratista).",
    "tomador_nit": "NIT o documento del tomador.",
    "asegurado_beneficiario": "Asegurado y beneficiario (la entidad contratante).",
    "numero_contrato": "Número del contrato o convenio que garantiza la póliza.",
    "objeto": "Objeto del contrato, resumido en una frase.",
    "vigencia_desde": "Inicio de vigencia general, formato AAAA-MM-DD.",
    "vigencia_hasta": "Fin de vigencia general (la más tardía de los amparos), formato AAAA-MM-DD.",
    "fecha_expedicion": "Fecha de expedición, formato AAAA-MM-DD.",
    "valor_asegurado": "Valor asegurado total en pesos, solo dígitos (sin puntos ni signo).",
    "valor_prima": "Valor de la prima (sin IVA si se distingue), solo dígitos.",
    "valor_contrato": "Valor del contrato garantizado, solo dígitos.",
}

_CAMPO = {
    "type": "object",
    "properties": {
        "valor": {"type": "string"},
        "evidencia": {"type": "string"},
    },
    "required": ["valor", "evidencia"],
    "additionalProperties": False,
}

ESQUEMA = {
    "type": "object",
    "properties": {
        **{nombre: _CAMPO for nombre in CAMPOS_TEXTO},
        "tipo": {
            "type": "object",
            "properties": {"valor": {"type": "string", "enum": TIPOS}, "evidencia": {"type": "string"}},
            "required": ["valor", "evidencia"],
            "additionalProperties": False,
        },
        "amparos": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "nombre": {"type": "string"},
                    "valor_asegurado": {"type": "string"},
                    "vigencia_desde": {"type": "string"},
                    "vigencia_hasta": {"type": "string"},
                },
                "required": ["nombre", "valor_asegurado", "vigencia_desde", "vigencia_hasta"],
                "additionalProperties": False,
            },
        },
        "es_poliza": {"type": "boolean"},
        "observaciones": {"type": "string"},
    },
    "required": [*CAMPOS_TEXTO, "tipo", "amparos", "es_poliza", "observaciones"],
    "additionalProperties": False,
}

INSTRUCCIONES = (
    "Eres analista de seguros de IDEXUD (Universidad Distrital, Colombia). Lee la póliza adjunta "
    "y extrae los datos del formulario.\n\n"
    "Reglas:\n"
    "- En «evidencia» copia el fragmento literal del documento (máximo unas 20 palabras) del que "
    "sale el valor. Si el dato no aparece, deja «valor» y «evidencia» vacíos: no lo deduzcas.\n"
    "- Fechas en formato AAAA-MM-DD. Montos solo con dígitos, sin puntos, comas ni signo $.\n"
    "- «tipo» es el amparo principal: CUMPLIMIENTO para garantías únicas de cumplimiento de "
    "contratos estatales, RCE para responsabilidad civil extracontractual, CALIDAD_SERVICIO, "
    "PAGO_SALARIOS (salarios y prestaciones), ESTABILIDAD_OBRA, CORRECTO_MANEJO (buen manejo del "
    "anticipo), RESPONSABILIDAD_CIVIL u OTRO.\n"
    "- En «amparos» lista cada amparo con su valor y vigencia.\n"
    "- «es_poliza» es falso si el documento no es una póliza o un certificado de seguro.\n"
    "- En «observaciones» anota en una o dos frases lo que deba revisar una persona "
    "(datos ilegibles, valores que no cuadran). Vacío si no hay nada.\n\n"
    "Campos:\n" + "\n".join(f"- {k}: {v}" for k, v in CAMPOS_TEXTO.items())
)


class IANoDisponible(Exception):
    """La función de IA no está configurada en el servidor."""


class IARechazo(Exception):
    """El modelo no pudo procesar el documento."""


@dataclass
class Resultado:
    datos: dict
    modelo: str
    tokens_entrada: int
    tokens_salida: int


_cliente: anthropic.AsyncAnthropic | None = None


def _cliente_ia() -> anthropic.AsyncAnthropic:
    global _cliente
    if not settings.ANTHROPIC_API_KEY:
        raise IANoDisponible("Configure ANTHROPIC_API_KEY en el servidor para usar la lectura con IA.")
    if _cliente is None:
        _cliente = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY, timeout=170.0)
    return _cliente


async def extraer_poliza(contenido: bytes, content_type: str) -> Resultado:
    cliente = _cliente_ia()
    if content_type == "application/pdf":
        adjunto = {"type": "document", "source": {
            "type": "base64", "media_type": "application/pdf",
            "data": base64.standard_b64encode(contenido).decode()}}
    else:
        adjunto = {"type": "image", "source": {
            "type": "base64", "media_type": content_type,
            "data": base64.standard_b64encode(contenido).decode()}}

    try:
        respuesta = await cliente.beta.messages.create(
            model=settings.CLAUDE_MODEL,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": ESQUEMA}},
            system=INSTRUCCIONES,
            messages=[{"role": "user", "content": [
                adjunto, {"type": "text", "text": "Extrae los datos de esta póliza."}]}],
        )
    except anthropic.AuthenticationError as exc:
        raise IANoDisponible("La clave de la API de Claude no es válida.") from exc
    except anthropic.RateLimitError as exc:
        raise IARechazo("El servicio de IA está ocupado. Intente en un minuto.") from exc
    except anthropic.BadRequestError as exc:
        logger.warning("Claude rechazó la solicitud: %s", exc.message)
        raise IARechazo("El documento no se pudo procesar (¿PDF protegido o muy grande?).") from exc
    except anthropic.APIConnectionError as exc:
        raise IARechazo("No hay conexión con el servicio de IA.") from exc
    except anthropic.APIStatusError as exc:
        logger.error("Error de la API de Claude %s", exc.status_code)
        raise IARechazo("El servicio de IA respondió con un error. Intente más tarde.") from exc

    if respuesta.stop_reason == "refusal":
        raise IARechazo("El modelo no procesó este documento.")
    if respuesta.stop_reason == "max_tokens":
        raise IARechazo("El documento es demasiado extenso para leerlo de una vez.")
    texto = next((b.text for b in respuesta.content if b.type == "text"), None)
    if not texto:
        raise IARechazo("La IA no devolvió datos.")
    datos = json.loads(texto)
    return Resultado(datos=datos, modelo=respuesta.model,
                     tokens_entrada=respuesta.usage.input_tokens,
                     tokens_salida=respuesta.usage.output_tokens)


def _normalizar(texto: str) -> str:
    import unicodedata

    t = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    for palabra in ("s.a.", "s.a", " sa ", "compania", "de seguros", "seguros", "generales", "."):
        t = t.replace(palabra, " ")
    return " ".join(t.split())


def _solo_digitos(texto: str) -> str:
    return "".join(c for c in (texto or "") if c.isdigit())


def mejor_coincidencia(nombre: str, nit: str, opciones: list[tuple[int, str, str | None]]) -> int | None:
    """Devuelve el id de la opción (id, nombre, nit) que mejor coincide, o None."""
    nit_buscado = _solo_digitos(nit)[:9]
    if nit_buscado:
        for id_, _, nit_opcion in opciones:
            if nit_opcion and _solo_digitos(nit_opcion)[:9] == nit_buscado:
                return id_
    objetivo = _normalizar(nombre)
    if not objetivo:
        return None
    mejor, puntaje = None, 0.0
    for id_, nombre_opcion, _ in opciones:
        p = SequenceMatcher(None, objetivo, _normalizar(nombre_opcion)).ratio()
        if p > puntaje:
            mejor, puntaje = id_, p
    return mejor if puntaje >= 0.72 else None
