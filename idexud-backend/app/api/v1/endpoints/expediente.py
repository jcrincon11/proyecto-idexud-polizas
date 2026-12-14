"""
Expediente de auditoría en un clic e informe mensual en PDF.

El ZIP del expediente contiene:
  indice.pdf          ficha + lista de documentos con su SHA-256 + bitácora
  documentos/...      los archivos originales
  bitacora.json       historial completo (máquina-legible)
  SHA256SUMS.txt      huellas de todos los archivos (verificables con sha256sum -c)
"""

import hashlib
import io
import json
import re
import zipfile
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUser, get_db
from app.api.v1.endpoints.auditoria import linea_de_tiempo
from app.models.documento import Documento
from app.models.poliza import Poliza
from app.models.proyecto_siexud import ProyectoSiexud
from app.services import cobertura_service, documentos_service, informe_service, pdf_service
from app.services.auditoria_service import registrar_evento
from app.services.correo import pesos

router = APIRouter(tags=["Expediente y reportes"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


def _seguro(nombre: str) -> str:
    return re.sub(r"[^\w.\- ]+", "_", nombre)[:120]


def _ficha_poliza(p: Poliza) -> list[tuple[str, str]]:
    return [
        ("Póliza", p.numero_poliza), ("Tipo", p.tipo.value), ("Estado", p.estado.value),
        ("Aseguradora", p.aseguradora.nombre if p.aseguradora else "—"),
        ("Contratista / entidad", p.contratista.nombre_razon_social if p.contratista else "—"),
        ("Corredor", p.corredor.empresa if p.corredor else "—"),
        ("Contrato", p.numero_contrato or "—"),
        ("Proyecto SIEXUD", f"{p.proyecto_siexud.numero_interno} — {p.proyecto_siexud.nombre[:120]}"
         if p.proyecto_siexud else "Sin vincular"),
        ("Vigencia", f"{p.vigencia_desde:%d/%m/%Y} a {p.vigencia_hasta:%d/%m/%Y}"),
        ("Valor asegurado", pesos(p.valor_asegurado)), ("Prima", pesos(p.valor_prima)),
        ("Estado de cartera", p.estado_cartera.value if p.estado_cartera else "—"),
    ]


async def _armar_zip(db: AsyncSession, titulo: str, ficha: list[tuple[str, str]], polizas: list[Poliza],
                     usuario: str) -> bytes:
    archivos, eventos, sumas = [], [], []
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for p in polizas:
            docs = (await db.execute(select(Documento).where(Documento.poliza_id == p.id))).scalars().all()
            for d in docs:
                ruta = documentos_service.ruta_absoluta(d.ruta)
                if not ruta.exists():
                    continue
                contenido = ruta.read_bytes()
                sha = hashlib.sha256(contenido).hexdigest()
                nombre_zip = f"documentos/{_seguro(p.numero_poliza)}/{d.id}-{_seguro(d.nombre_original)}"
                z.writestr(nombre_zip, contenido)
                sumas.append(f"{sha}  {nombre_zip}")
                archivos.append({
                    "nombre": nombre_zip.split("/", 1)[1], "tipo": d.tipo.value, "subido_por": d.subido_por,
                    "fecha": d.created_at.strftime("%d/%m/%Y %H:%M"),
                    "sha256": sha + ("" if sha == d.sha256 else "  ⚠ DIFERENTE AL REGISTRADO"),
                })
            for e in await linea_de_tiempo(db, p.id):
                eventos.append({**e, "poliza": p.numero_poliza})
        eventos.sort(key=lambda e: e["fecha"])
        bitacora = json.dumps(eventos, ensure_ascii=False, indent=2, default=str).encode()
        z.writestr("bitacora.json", bitacora)
        sumas.append(f"{hashlib.sha256(bitacora).hexdigest()}  bitacora.json")

        indice = pdf_service.indice_expediente(
            titulo, ficha, archivos,
            [{"fecha": e["fecha"][:16].replace("T", " "), "usuario": e["usuario"], "accion": e["accion"],
              "descripcion": f"[{e['poliza']}] {e.get('descripcion') or ''}"} for e in eventos],
            usuario,
        )
        z.writestr("indice.pdf", indice)
        sumas.append(f"{hashlib.sha256(indice).hexdigest()}  indice.pdf")
        z.writestr("SHA256SUMS.txt", "\n".join(sumas) + "\n")
    return buffer.getvalue()


def _cargar():
    return select(Poliza).options(
        selectinload(Poliza.aseguradora), selectinload(Poliza.contratista),
        selectinload(Poliza.corredor), selectinload(Poliza.proyecto_siexud),
    )


@router.get("/polizas/{poliza_id}/expediente.zip", summary="Expediente de auditoría de una póliza")
async def expediente_poliza(poliza_id: int, db: DbSession, usuario: CurrentUser):
    p = (await db.execute(_cargar().where(Poliza.id == poliza_id))).scalar_one_or_none()
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Póliza no encontrada.")
    contenido = await _armar_zip(db, f"Expediente de la póliza {p.numero_poliza}", _ficha_poliza(p), [p], usuario.email)
    registrar_evento(db.sync_session, accion="GENERAR_EXPEDIENTE", entidad="poliza", entidad_id=p.id,
                     poliza_id=p.id, descripcion=f"Expediente de auditoría generado ({len(contenido) // 1024} KB)")
    await db.commit()
    return Response(contenido, media_type="application/zip", headers={
        "Content-Disposition": f'attachment; filename="expediente-{_seguro(p.numero_poliza)}-{date.today()}.zip"'})


@router.get("/proyectos/{proyecto_id}/expediente.zip", summary="Expediente de auditoría de un contrato")
async def expediente_proyecto(proyecto_id: int, db: DbSession, usuario: CurrentUser):
    proyecto = await db.get(ProyectoSiexud, proyecto_id)
    if proyecto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Proyecto no encontrado.")
    polizas = list((await db.execute(_cargar().where(Poliza.proyecto_siexud_id == proyecto_id))).scalars().all())
    evaluacion = cobertura_service.evaluar(proyecto, await cobertura_service.requisitos_de(db, proyecto_id), polizas)
    ficha = [
        ("Proyecto SIEXUD", f"{proyecto.numero_interno} — {proyecto.nombre[:150]}"),
        ("Contrato", proyecto.numero_externo or "—"), ("Entidad", proyecto.entidad_contratante or "—"),
        ("Estado", proyecto.estado or "—"), ("Valor vigente", pesos(proyecto.valor_vigente)),
        ("Fin vigente", proyecto.fecha_fin_vigente.strftime("%d/%m/%Y") if proyecto.fecha_fin_vigente else "—"),
        ("Pólizas", ", ".join(p.numero_poliza for p in polizas) or "Ninguna"),
        ("Cobertura", evaluacion.semaforo + ": " + ("; ".join(
            pr for a in evaluacion.amparos for pr in a.problemas) or "cumple los requisitos")),
    ]
    contenido = await _armar_zip(db, f"Expediente del contrato {proyecto.numero_externo or proyecto.numero_interno}",
                                 ficha, polizas, usuario.email)
    return Response(contenido, media_type="application/zip", headers={
        "Content-Disposition": f'attachment; filename="expediente-proyecto-{proyecto.numero_interno}-{date.today()}.zip"'})


@router.get("/reportes/informe.pdf", summary="Informe ejecutivo mensual en PDF")
async def informe(db: DbSession):
    hoy = date.today()
    contenido = await informe_service.generar(db, hoy)
    return Response(contenido, media_type="application/pdf", headers={
        "Content-Disposition": f'inline; filename="informe-idexud-{hoy:%Y-%m}.pdf"'})
