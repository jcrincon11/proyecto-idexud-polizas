"""
Almacenamiento de documentos.

- Se valida el tipo REAL del archivo por su firma de bytes (no por la extensión
  ni por el Content-Type que manda el navegador): solo PDF, PNG y JPG.
- Se guarda con nombre UUID en UPLOAD_DIR/polizas/<id>/ (nunca con el nombre
  original, para evitar rutas maliciosas o colisiones).
- Se calcula SHA-256: permite demostrar en el expediente que el archivo no cambió.
"""

import asyncio
import hashlib
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

FIRMAS = {
    b"%PDF-": ("application/pdf", ".pdf"),
    b"\x89PNG\r\n\x1a\n": ("image/png", ".png"),
    b"\xff\xd8\xff": ("image/jpeg", ".jpg"),
}


def raiz() -> Path:
    return Path(settings.UPLOAD_DIR).resolve()


def detectar_tipo(contenido: bytes) -> tuple[str, str] | None:
    for firma, tipo in FIRMAS.items():
        if contenido.startswith(firma):
            return tipo
    return None


async def leer_y_validar(archivo: UploadFile) -> tuple[bytes, str, str]:
    """Devuelve (contenido, content_type, extensión) o lanza 413/415."""
    limite = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    contenido = await archivo.read(limite + 1)
    if len(contenido) > limite:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            f"El archivo supera el máximo de {settings.MAX_UPLOAD_SIZE_MB} MB.")
    if not contenido:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "El archivo está vacío.")
    tipo = detectar_tipo(contenido)
    if tipo is None:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                            "Formato no permitido: solo se aceptan PDF, PNG o JPG.")
    return contenido, tipo[0], tipo[1]


async def guardar(poliza_id: int, contenido: bytes, extension: str) -> tuple[str, str]:
    """Guarda el archivo y devuelve (ruta_relativa, sha256)."""
    relativa = Path("polizas") / str(poliza_id) / f"{uuid.uuid4().hex}{extension}"
    destino = raiz() / relativa

    def _escribir():
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(contenido)

    await asyncio.to_thread(_escribir)
    return relativa.as_posix(), hashlib.sha256(contenido).hexdigest()


def ruta_absoluta(relativa: str) -> Path:
    ruta = (raiz() / relativa).resolve()
    if raiz() not in ruta.parents:  # defensa contra path traversal
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Ruta de documento inválida.")
    return ruta


async def eliminar_archivo(relativa: str) -> None:
    ruta = ruta_absoluta(relativa)
    await asyncio.to_thread(lambda: ruta.unlink(missing_ok=True))
