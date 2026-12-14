"""
Proveedores de IA intercambiables: Gemini, Ollama (local) y Claude.

Todos ofrecen lo mismo: recibir instrucciones + texto (+ un PDF o imagen
opcional) y devolver un JSON que cumple un esquema. El orden se configura en
IA_PROVEEDORES (por defecto "gemini,ollama"): si el primero falla por falta
de clave, sin conexión, límite diario o error del servicio, se usa el
siguiente.

Solo se usa httpx (ya instalado) para Gemini y Ollama.
"""

import base64
import copy
import io
import json
import logging
from dataclasses import dataclass

import httpx

from app.core.config import settings

logger = logging.getLogger("idexud.ia")


class IANoDisponible(Exception):
    """Ningún proveedor de IA está configurado o disponible."""


class IARechazo(Exception):
    """El proveedor respondió, pero no pudo procesar la solicitud."""


class _FalloProveedor(Exception):
    """Fallo de un proveedor concreto: se intenta con el siguiente."""


@dataclass
class RespuestaIA:
    datos: dict
    modelo: str
    tokens_entrada: int = 0
    tokens_salida: int = 0


@dataclass
class Adjunto:
    contenido: bytes
    tipo: str  # application/pdf, image/png, image/jpeg...


# ─────────────────────────────────────────────────────────────────────────────
# Gemini (API REST de Google AI Studio)
# ─────────────────────────────────────────────────────────────────────────────

def _sin_additional_properties(esquema):
    """Gemini no acepta additionalProperties en todos sus modelos: se quita."""
    if isinstance(esquema, dict):
        return {k: _sin_additional_properties(v) for k, v in esquema.items() if k != "additionalProperties"}
    if isinstance(esquema, list):
        return [_sin_additional_properties(v) for v in esquema]
    return esquema


async def _gemini(sistema: str, texto: str, esquema: dict, adjunto: Adjunto | None) -> RespuestaIA:
    if not settings.GEMINI_API_KEY:
        raise _FalloProveedor("Gemini sin GEMINI_API_KEY")
    partes = []
    if adjunto:
        partes.append({"inline_data": {"mime_type": adjunto.tipo,
                                       "data": base64.b64encode(adjunto.contenido).decode()}})
    partes.append({"text": texto})
    cuerpo = {
        "system_instruction": {"parts": [{"text": sistema}]},
        "contents": [{"role": "user", "parts": partes}],
        "generationConfig": {
            "temperature": 0,
            "responseMimeType": "application/json",
            "responseJsonSchema": _sin_additional_properties(copy.deepcopy(esquema)),
        },
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent"
    try:
        async with httpx.AsyncClient(timeout=120) as cliente:
            r = await cliente.post(url, json=cuerpo, headers={"x-goog-api-key": settings.GEMINI_API_KEY})
    except httpx.HTTPError as exc:
        raise _FalloProveedor(f"Gemini sin conexión ({type(exc).__name__})") from exc
    if r.status_code != 200:
        # 400 clave/argumento inválido, 403 permiso, 404 modelo, 429 límite diario, 5xx servicio
        detalle = r.json().get("error", {}).get("message", "")[:200] if r.headers.get("content-type", "").startswith("application/json") else ""
        raise _FalloProveedor(f"Gemini respondió {r.status_code}: {detalle}")
    d = r.json()
    try:
        candidato = d["candidates"][0]
        if candidato.get("finishReason") not in (None, "STOP"):
            raise _FalloProveedor(f"Gemini terminó con {candidato.get('finishReason')}")
        texto_json = "".join(p.get("text", "") for p in candidato["content"]["parts"])
        datos = json.loads(texto_json)
    except (KeyError, IndexError, json.JSONDecodeError) as exc:
        raise _FalloProveedor("Gemini devolvió una respuesta sin JSON válido") from exc
    uso = d.get("usageMetadata", {})
    return RespuestaIA(datos, f"gemini:{settings.GEMINI_MODEL}",
                       uso.get("promptTokenCount", 0), uso.get("candidatesTokenCount", 0))


# ─────────────────────────────────────────────────────────────────────────────
# Ollama (local)
# ─────────────────────────────────────────────────────────────────────────────

def texto_de_pdf(contenido: bytes, max_caracteres: int = 30000) -> str:
    from pypdf import PdfReader

    try:
        lector = PdfReader(io.BytesIO(contenido))
        texto = "\n".join((pagina.extract_text() or "") for pagina in lector.pages)
    except Exception as exc:  # PDF dañado o cifrado
        raise _FalloProveedor("No se pudo leer el texto del PDF") from exc
    texto = texto.strip()
    if not texto:
        raise _FalloProveedor("El PDF no tiene texto (¿es un escaneo?); la IA local no lee imágenes")
    return texto[:max_caracteres]


async def _ollama(sistema: str, texto: str, esquema: dict, adjunto: Adjunto | None) -> RespuestaIA:
    if not settings.OLLAMA_URL:
        raise _FalloProveedor("Ollama sin OLLAMA_URL")
    if adjunto:
        if adjunto.tipo != "application/pdf":
            raise _FalloProveedor("La IA local no lee imágenes")
        texto = f"{texto}\n\n--- TEXTO DEL DOCUMENTO ---\n{texto_de_pdf(adjunto.contenido)}"
    cuerpo = {
        "model": settings.OLLAMA_MODEL,
        "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": texto}],
        "format": esquema,
        "stream": False,
        "options": {"temperature": 0},
    }
    try:
        async with httpx.AsyncClient(timeout=300) as cliente:
            r = await cliente.post(f"{settings.OLLAMA_URL.rstrip('/')}/api/chat", json=cuerpo)
    except httpx.HTTPError as exc:
        raise _FalloProveedor(f"Ollama no responde en {settings.OLLAMA_URL} ({type(exc).__name__})") from exc
    if r.status_code != 200:
        raise _FalloProveedor(f"Ollama respondió {r.status_code}: {r.text[:200]}")
    d = r.json()
    try:
        datos = json.loads(d["message"]["content"])
    except (KeyError, json.JSONDecodeError) as exc:
        raise _FalloProveedor("Ollama devolvió una respuesta sin JSON válido") from exc
    return RespuestaIA(datos, f"ollama:{settings.OLLAMA_MODEL}",
                       d.get("prompt_eval_count", 0), d.get("eval_count", 0))


# ─────────────────────────────────────────────────────────────────────────────
# Claude (si hay ANTHROPIC_API_KEY)
# ─────────────────────────────────────────────────────────────────────────────

async def _claude(sistema: str, texto: str, esquema: dict, adjunto: Adjunto | None) -> RespuestaIA:
    if not settings.ANTHROPIC_API_KEY:
        raise _FalloProveedor("Claude sin ANTHROPIC_API_KEY")
    import anthropic

    contenido = []
    if adjunto:
        bloque = "document" if adjunto.tipo == "application/pdf" else "image"
        contenido.append({"type": bloque, "source": {
            "type": "base64", "media_type": adjunto.tipo,
            "data": base64.standard_b64encode(adjunto.contenido).decode()}})
    contenido.append({"type": "text", "text": texto})
    cliente = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY, timeout=170.0)
    try:
        r = await cliente.messages.create(
            model=settings.CLAUDE_MODEL, max_tokens=16000, system=sistema,
            output_config={"format": {"type": "json_schema", "schema": esquema}},
            messages=[{"role": "user", "content": contenido}],
        )
    except anthropic.APIError as exc:
        raise _FalloProveedor(f"Claude: {type(exc).__name__}") from exc
    if r.stop_reason in ("refusal", "max_tokens"):
        raise IARechazo("El modelo no pudo procesar este documento completo.")
    texto_json = next((b.text for b in r.content if b.type == "text"), "")
    try:
        datos = json.loads(texto_json)
    except json.JSONDecodeError as exc:
        raise _FalloProveedor("Claude devolvió una respuesta sin JSON válido") from exc
    return RespuestaIA(datos, r.model, r.usage.input_tokens, r.usage.output_tokens)


PROVEEDORES = {"gemini": _gemini, "ollama": _ollama, "claude": _claude}


async def generar_json(sistema: str, texto: str, esquema: dict, adjunto: Adjunto | None = None) -> RespuestaIA:
    """Pide al primer proveedor disponible un JSON que cumpla `esquema`."""
    fallos = []
    for nombre in settings.ia_proveedores:
        funcion = PROVEEDORES.get(nombre)
        if funcion is None:
            fallos.append(f"proveedor desconocido «{nombre}»")
            continue
        try:
            return await funcion(sistema, texto, esquema, adjunto)
        except _FalloProveedor as exc:
            logger.warning("IA: %s; se intenta el siguiente proveedor", exc)
            fallos.append(str(exc))
    raise IANoDisponible(
        "No hay un servicio de IA disponible. Revise GEMINI_API_KEY o que Ollama esté abierto. "
        "Detalle: " + "; ".join(fallos)
    )


async def estado() -> dict:
    """Qué proveedores están configurados y cuáles responden (sin gastar cuota)."""
    resultado = []
    for nombre in settings.ia_proveedores:
        if nombre == "gemini":
            resultado.append({"proveedor": "gemini", "modelo": settings.GEMINI_MODEL,
                              "configurado": bool(settings.GEMINI_API_KEY)})
        elif nombre == "ollama":
            disponible, modelos = False, []
            try:
                async with httpx.AsyncClient(timeout=3) as c:
                    r = await c.get(f"{settings.OLLAMA_URL.rstrip('/')}/api/tags")
                modelos = [m["name"] for m in r.json().get("models", [])]
                disponible = settings.OLLAMA_MODEL in modelos
            except (httpx.HTTPError, ValueError, KeyError):
                pass
            resultado.append({"proveedor": "ollama", "modelo": settings.OLLAMA_MODEL, "configurado": disponible})
        elif nombre == "claude":
            resultado.append({"proveedor": "claude", "modelo": settings.CLAUDE_MODEL,
                              "configurado": bool(settings.ANTHROPIC_API_KEY)})
    return {"disponible": any(p["configurado"] for p in resultado), "proveedores": resultado}
