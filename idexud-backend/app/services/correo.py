"""
Envío de correos (alertas, resumen semanal, enlaces a corredores).

- MAIL_ENABLED=true  → SMTP real (STARTTLS o SSL) con las credenciales del .env.
- MAIL_ENABLED=false → el correo se guarda como .html en UPLOAD_DIR/bandeja_salida
  para revisarlo en desarrollo o en una demo sin servidor de correo.

Las plantillas usan los colores institucionales de la UD.
"""

import asyncio
import html
import logging
import re
import smtplib
import ssl
from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from app.core.config import settings

logger = logging.getLogger("idexud.correo")

NARANJA = "#CC6628"
GRIS = "#595959"


@dataclass
class ResultadoEnvio:
    ok: bool
    detalle: str


def _enviar_smtp(mensaje: EmailMessage) -> None:
    if settings.MAIL_SSL_TLS:
        with smtplib.SMTP_SSL(settings.MAIL_SERVER, settings.MAIL_PORT,
                              context=ssl.create_default_context(), timeout=30) as smtp:
            if settings.MAIL_USERNAME:
                smtp.login(settings.MAIL_USERNAME, settings.MAIL_PASSWORD)
            smtp.send_message(mensaje)
    else:
        with smtplib.SMTP(settings.MAIL_SERVER, settings.MAIL_PORT, timeout=30) as smtp:
            if settings.MAIL_STARTTLS:
                smtp.starttls(context=ssl.create_default_context())
            if settings.MAIL_USERNAME:
                smtp.login(settings.MAIL_USERNAME, settings.MAIL_PASSWORD)
            smtp.send_message(mensaje)


Adjunto = tuple[str, bytes, str]  # (nombre, contenido, tipo MIME)


def _guardar_en_bandeja(destinatarios: list[str], asunto: str, cuerpo_html: str,
                        adjuntos: list[Adjunto] | None = None) -> Path:
    carpeta = Path(settings.UPLOAD_DIR) / "bandeja_salida"
    carpeta.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", asunto.lower())[:60].strip("-")
    ruta = carpeta / f"{datetime.now():%Y%m%d-%H%M%S-%f}-{slug}.html"
    encabezado = (
        f"<!-- Para: {html.escape(', '.join(destinatarios))} | Asunto: {html.escape(asunto)} -->\n"
    )
    ruta.write_text(encabezado + cuerpo_html, encoding="utf-8")
    for nombre, contenido, _ in adjuntos or []:
        (carpeta / f"{ruta.stem}-{Path(nombre).name}").write_bytes(contenido)
    return ruta


async def enviar_correo(destinatarios: list[str], asunto: str, cuerpo_html: str,
                        adjuntos: list[Adjunto] | None = None) -> ResultadoEnvio:
    destinatarios = sorted({d.strip() for d in destinatarios if d and "@" in d})
    if not destinatarios:
        return ResultadoEnvio(False, "Sin destinatarios válidos.")

    if not settings.MAIL_ENABLED:
        ruta = await asyncio.to_thread(_guardar_en_bandeja, destinatarios, asunto, cuerpo_html, adjuntos)
        logger.info("Correo guardado en bandeja local: %s", ruta.name)
        return ResultadoEnvio(True, f"Correo deshabilitado: guardado en bandeja local ({ruta.name}).")

    mensaje = EmailMessage()
    mensaje["From"] = settings.MAIL_FROM
    mensaje["To"] = ", ".join(destinatarios)
    mensaje["Subject"] = asunto
    mensaje.set_content(re.sub(r"<[^>]+>", "", cuerpo_html))  # alternativa en texto plano
    mensaje.add_alternative(cuerpo_html, subtype="html")
    for nombre, contenido, mime in adjuntos or []:
        principal, _, secundario = mime.partition("/")
        mensaje.add_attachment(contenido, maintype=principal, subtype=secundario, filename=nombre)
    try:
        await asyncio.to_thread(_enviar_smtp, mensaje)
    except Exception as exc:  # noqa: BLE001 — se registra el motivo exacto en la alerta
        logger.error("Fallo SMTP enviando '%s': %s", asunto, exc)
        return ResultadoEnvio(False, f"{type(exc).__name__}: {exc}"[:500])
    return ResultadoEnvio(True, "Enviado por SMTP.")


# ─────────────────────────────────────────────────────────────────────────────
# Plantillas
# ─────────────────────────────────────────────────────────────────────────────

def plantilla(titulo: str, cuerpo: str, boton_texto: str | None = None, boton_url: str | None = None) -> str:
    boton = ""
    if boton_texto and boton_url:
        boton = (
            f'<p style="margin:28px 0 8px"><a href="{html.escape(boton_url)}" '
            f'style="background:{NARANJA};color:#fff;text-decoration:none;padding:12px 22px;'
            f'border-radius:8px;font-weight:600;display:inline-block">{html.escape(boton_texto)}</a></p>'
        )
    return f"""<!DOCTYPE html>
<html lang="es"><body style="margin:0;background:#F7F7F7;font-family:Segoe UI,Arial,sans-serif;color:{GRIS}">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="padding:24px 0">
<tr><td align="center">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="background:#fff;border-radius:12px;overflow:hidden">
<tr><td style="background:{NARANJA};padding:20px 28px;color:#fff">
<div style="font-size:12px;letter-spacing:.08em;text-transform:uppercase;opacity:.9">IDEXUD · Universidad Distrital</div>
<div style="font-size:20px;font-weight:700;margin-top:4px">{html.escape(titulo)}</div>
</td></tr>
<tr><td style="padding:28px;font-size:15px;line-height:1.55">{cuerpo}{boton}</td></tr>
<tr><td style="padding:16px 28px;background:#EFEFEF;font-size:12px;color:#7a7a7a">
Mensaje automático del Sistema de Gestión de Pólizas IDEXUD. No responda a este correo.
</td></tr></table></td></tr></table></body></html>"""


def tabla(filas: list[tuple[str, str]]) -> str:
    celdas = "".join(
        f'<tr><td style="padding:6px 12px 6px 0;color:#7a7a7a;white-space:nowrap">{html.escape(k)}</td>'
        f'<td style="padding:6px 0;font-weight:600">{html.escape(v)}</td></tr>'
        for k, v in filas
    )
    return f'<table role="presentation" style="border-collapse:collapse;margin:16px 0">{celdas}</table>'


def pesos(valor) -> str:
    if valor is None:
        return "—"
    return "$ " + f"{float(valor):,.0f}".replace(",", ".")
