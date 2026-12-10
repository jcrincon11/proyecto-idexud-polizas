"""
Lectura automática del PDF de una póliza con IA (N-07).

Se envía el PDF al proveedor de IA configurado (Gemini, Ollama o Claude) con salida estructurada (JSON Schema): el
modelo devuelve cada campo del formulario junto con el fragmento literal del
PDF del que lo sacó ("evidencia"), para que la persona pueda verificarlo.

Nada se guarda aquí: el endpoint devuelve una propuesta y el usuario la revisa
y confirma en el formulario de la póliza.
"""

import logging
from difflib import SequenceMatcher

from app.services import ia_proveedores as prov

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


# Las excepciones viven en ia_proveedores; se reexportan para los endpoints.
IANoDisponible = prov.IANoDisponible
IARechazo = prov.IARechazo
Resultado = prov.RespuestaIA


async def extraer_poliza(contenido: bytes, content_type: str) -> Resultado:
    """Lee la póliza con el primer proveedor disponible (Gemini → Ollama → Claude)."""
    respuesta = await prov.generar_json(
        INSTRUCCIONES, "Extrae los datos de esta póliza.", ESQUEMA,
        prov.Adjunto(contenido, content_type),
    )
    faltan = [c for c in ESQUEMA["required"] if c not in respuesta.datos]
    if faltan:
        raise IARechazo(f"La IA devolvió datos incompletos (faltan: {', '.join(faltan[:5])}).")
    return respuesta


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
