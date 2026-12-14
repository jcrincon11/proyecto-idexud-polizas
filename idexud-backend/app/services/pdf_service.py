"""
Generación de PDF con ReportLab:
  - indice_expediente(): índice del expediente de auditoría con la huella
    SHA-256 de cada archivo.
  - informe_mensual(): informe ejecutivo de pólizas y cartera.
"""

import io
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NARANJA = colors.HexColor("#CC6628")
GRIS = colors.HexColor("#595959")
GRIS_CLARO = colors.HexColor("#EFEFEF")

_estilos = getSampleStyleSheet()
TITULO = ParagraphStyle("titulo", parent=_estilos["Title"], textColor=NARANJA, fontSize=18, spaceAfter=6)
SUB = ParagraphStyle("sub", parent=_estilos["Normal"], textColor=GRIS, fontSize=9)
H2 = ParagraphStyle("h2", parent=_estilos["Heading2"], textColor=GRIS, fontSize=12, spaceBefore=12)
NORMAL = ParagraphStyle("n", parent=_estilos["Normal"], fontSize=9, leading=12)
CELDA = ParagraphStyle("celda", parent=_estilos["Normal"], fontSize=7.5, leading=9)
MONO = ParagraphStyle("mono", parent=CELDA, fontName="Courier", fontSize=6.5)


def _tabla(datos, anchos, encabezado=True):
    t = Table(datos, colWidths=anchos, repeatRows=1 if encabezado else 0)
    estilo = [
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CCCCCC")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
    ]
    if encabezado:
        estilo += [("BACKGROUND", (0, 0), (-1, 0), NARANJA), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
    estilo += [("BACKGROUND", (0, i), (-1, i), GRIS_CLARO) for i in range(2, len(datos), 2)]
    t.setStyle(TableStyle(estilo))
    return t


def _pie(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(GRIS)
    canvas.drawString(1.5 * cm, 1 * cm, "IDEXUD · Universidad Distrital Francisco José de Caldas")
    canvas.drawRightString(doc.pagesize[0] - 1.5 * cm, 1 * cm, f"Página {doc.page}")
    canvas.restoreState()


def indice_expediente(titulo: str, ficha: list[tuple[str, str]], archivos: list[dict],
                      eventos: list[dict], generado_por: str) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=1.5 * cm, rightMargin=1.5 * cm,
                            topMargin=1.5 * cm, bottomMargin=1.8 * cm, title=titulo)
    ancho = A4[0] - 3 * cm
    contenido = [
        Paragraph(titulo, TITULO),
        Paragraph(f"Generado el {datetime.now():%d/%m/%Y %H:%M} por {generado_por}", SUB),
        Spacer(1, 10),
        _tabla([[Paragraph(f"<b>{k}</b>", CELDA), Paragraph(v or "—", CELDA)] for k, v in ficha],
               [ancho * 0.3, ancho * 0.7], encabezado=False),
        Paragraph("Documentos incluidos", H2),
        Paragraph("La huella SHA-256 permite verificar que cada archivo no fue modificado: "
                  "cualquier cambio en un solo byte produce una huella distinta.", NORMAL),
        Spacer(1, 6),
    ]
    filas = [["#", "Archivo", "Tipo", "Subido por / fecha", "SHA-256"]]
    for i, a in enumerate(archivos, 1):
        filas.append([
            str(i), Paragraph(a["nombre"], CELDA), Paragraph(a["tipo"], CELDA),
            Paragraph(f"{a['subido_por']}<br/>{a['fecha']}", CELDA), Paragraph(a["sha256"], MONO),
        ])
    if len(filas) == 1:
        filas.append(["—", "Sin documentos adjuntos", "", "", ""])
    contenido.append(_tabla(filas, [ancho * 0.05, ancho * 0.3, ancho * 0.13, ancho * 0.2, ancho * 0.32]))

    contenido += [PageBreak(), Paragraph("Historial de cambios (bitácora de auditoría)", H2)]
    filas = [["Fecha", "Usuario", "Acción", "Descripción"]]
    for e in eventos:
        filas.append([Paragraph(e["fecha"], CELDA), Paragraph(e["usuario"], CELDA),
                      Paragraph(e["accion"], CELDA), Paragraph(e["descripcion"] or "", CELDA)])
    if len(filas) == 1:
        filas.append(["—", "", "", "Sin eventos registrados"])
    contenido.append(_tabla(filas, [ancho * 0.17, ancho * 0.23, ancho * 0.14, ancho * 0.46]))
    doc.build(contenido, onFirstPage=_pie, onLaterPages=_pie)
    return buffer.getvalue()


def informe_mensual(periodo: str, kpis: list[tuple[str, str]], vencen: list[list[str]],
                    cartera: list[list[str]], riesgo: list[list[str]], cobertura: list[list[str]]) -> bytes:
    buffer = io.BytesIO()
    pagina = landscape(A4)
    doc = SimpleDocTemplate(buffer, pagesize=pagina, leftMargin=1.5 * cm, rightMargin=1.5 * cm,
                            topMargin=1.3 * cm, bottomMargin=1.8 * cm, title=f"Informe {periodo}")
    ancho = pagina[0] - 3 * cm
    celdas_kpi = [[Paragraph(f"<font size=16 color='#CC6628'><b>{v}</b></font><br/>"
                             f"<font size=8 color='#595959'>{k}</font>", NORMAL) for k, v in kpis]]
    kpi = Table(celdas_kpi, colWidths=[ancho / len(kpis)] * len(kpis))
    kpi.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.25, colors.HexColor("#CCCCCC")),
                             ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CCCCCC")),
                             ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))

    def seccion(titulo, encabezados, filas, proporciones, vacio):
        datos = [encabezados] + [[Paragraph(str(c), CELDA) for c in f] for f in filas] if filas \
            else [encabezados, [vacio] + [""] * (len(encabezados) - 1)]
        return [Paragraph(titulo, H2), _tabla(datos, [ancho * p for p in proporciones])]

    contenido = [Paragraph(f"Informe de pólizas y cartera — {periodo}", TITULO),
                 Paragraph(f"Generado el {datetime.now():%d/%m/%Y %H:%M}", SUB), Spacer(1, 10), kpi]
    contenido += seccion("Pólizas que vencen en los próximos 60 días",
                         ["Vence", "Póliza", "Tipo", "Contratista / entidad", "Valor asegurado"],
                         vencen, [0.1, 0.18, 0.17, 0.38, 0.17], "Ninguna")
    contenido += seccion("Contratos con cobertura incompleta",
                         ["Proyecto", "Semáforo", "Problema"], cobertura, [0.45, 0.1, 0.45], "Ninguno")
    contenido += seccion("Pólizas con mayor riesgo", ["Póliza", "Nivel", "Puntaje", "Razones"],
                         riesgo, [0.18, 0.1, 0.08, 0.64], "Ninguna")
    contenido += seccion("Cartera pendiente de reintegro",
                         ["Póliza", "Centro de costos", "Orden de pago", "Días", "Prima"],
                         cartera, [0.2, 0.3, 0.2, 0.1, 0.2], "Sin cartera pendiente")
    doc.build(contenido, onFirstPage=_pie, onLaterPages=_pie)
    return buffer.getvalue()
