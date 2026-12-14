"""IA intercambiable (Gemini → Ollama → Claude) y asistente de preguntas (X-04).
Ninguna prueba llama a un servicio real: se simulan las respuestas HTTP."""

import io
import json
import uuid
from datetime import date, timedelta

import httpx
import pytest

from app.core import config
from app.services import ia_proveedores as prov
from tests.conftest import como

HOY = date.today()
ESQUEMA = {"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"],
           "additionalProperties": False}


def _simular_http(monkeypatch, manejador):
    """Todas las llamadas httpx de ia_proveedores van a `manejador`."""
    original = httpx.AsyncClient

    def cliente(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(manejador)
        return original(*args, **kwargs)

    monkeypatch.setattr(prov.httpx, "AsyncClient", cliente)


@pytest.fixture
def ia_configurada(monkeypatch):
    monkeypatch.setattr(config.settings, "GEMINI_API_KEY", "clave-de-prueba")
    monkeypatch.setattr(config.settings, "OLLAMA_URL", "http://ollama.prueba:11434")
    monkeypatch.setattr(config.settings, "IA_PROVEEDORES", "gemini,ollama")


async def test_usa_gemini_y_quita_additional_properties(monkeypatch, ia_configurada):
    enviados = []

    def manejador(req):
        enviados.append(json.loads(req.content))
        assert req.headers["x-goog-api-key"] == "clave-de-prueba"
        return httpx.Response(200, json={"candidates": [{"finishReason": "STOP",
                              "content": {"parts": [{"text": '{"x": "gemini"}'}]}}]})

    _simular_http(monkeypatch, manejador)
    r = await prov.generar_json("sistema", "hola", ESQUEMA)
    assert r.datos == {"x": "gemini"} and r.modelo.startswith("gemini:")
    assert "additionalProperties" not in json.dumps(enviados[0]["generationConfig"]["responseJsonSchema"])


async def test_si_gemini_llega_al_limite_usa_ollama(monkeypatch, ia_configurada):
    def manejador(req):
        if "googleapis" in str(req.url):
            return httpx.Response(429, json={"error": {"message": "cuota agotada"}})
        assert req.url.path == "/api/chat"
        return httpx.Response(200, json={"message": {"content": '{"x": "ollama"}'}})

    _simular_http(monkeypatch, manejador)
    r = await prov.generar_json("sistema", "hola", ESQUEMA)
    assert r.datos == {"x": "ollama"} and r.modelo.startswith("ollama:")


async def test_sin_ningun_proveedor_es_no_disponible(monkeypatch, ia_configurada):
    _simular_http(monkeypatch, lambda req: httpx.Response(503))
    with pytest.raises(prov.IANoDisponible):
        await prov.generar_json("sistema", "hola", ESQUEMA)


async def test_ollama_recibe_el_texto_del_pdf(monkeypatch, ia_configurada):
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 720, "POLIZA DE CUMPLIMIENTO No. 12-34-5678")
    c.save()
    monkeypatch.setattr(config.settings, "IA_PROVEEDORES", "ollama")
    recibido = []

    def manejador(req):
        recibido.append(json.loads(req.content)["messages"][1]["content"])
        return httpx.Response(200, json={"message": {"content": '{"x": "ok"}'}})

    _simular_http(monkeypatch, manejador)
    await prov.generar_json("sistema", "Extrae", ESQUEMA, prov.Adjunto(buf.getvalue(), "application/pdf"))
    assert "12-34-5678" in recibido[0]


# ── Asistente ────────────────────────────────────────────────────────────────

@pytest.fixture
async def polizas_asistente(cliente):
    h = como("JURIDICA")
    s = uuid.uuid4().hex[:6].upper()
    a = await cliente.post("/aseguradoras/", json={"nombre": f"Seguros Faro {s}", "nit": f"9{s}1"}, headers=h)
    c = await cliente.post("/contratistas/", json={"nombre_razon_social": f"Contr asis {s}",
                                                   "numero_identificacion": f"8{s}1"}, headers=h)
    for i, (dias, tipo) in enumerate([(5, "CUMPLIMIENTO"), (20, "CUMPLIMIENTO"), (200, "RCE")]):
        r = await cliente.post("/polizas/", headers=h, json={
            "numero_poliza": f"ASI-{s}-{i}", "tipo": tipo,
            "vigencia_desde": str(HOY - timedelta(days=30)), "vigencia_hasta": str(HOY + timedelta(days=dias)),
            "valor_asegurado": str(10_000_000 * (i + 1)),
            "aseguradora_id": a.json()["id"], "contratista_id": c.json()["id"]})
        assert r.status_code == 201, r.text
    return s


def _plan(**cambios):
    base = {"accion": "listar", "estado": "", "tipo": "", "vence_en_dias": 0, "texto": "",
            "estado_cartera": "", "orden": "vencimiento", "limite": 10, "explicacion": "prueba"}
    return {**base, **cambios}


async def test_asistente_ejecuta_el_plan(cliente, monkeypatch, polizas_asistente):
    s = polizas_asistente

    async def falso(sistema, texto, esquema, adjunto=None):
        assert "vencen" in texto
        return prov.RespuestaIA(_plan(tipo="CUMPLIMIENTO", vence_en_dias=30, texto=f"Faro {s}"), "ollama:prueba")

    monkeypatch.setattr(prov, "generar_json", falso)
    r = await cliente.post("/asistente", json={"pregunta": f"¿Qué cumplimientos de Faro {s} vencen este mes?"}, headers=como("PMO"))
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["total"] == 2
    assert [f["numero_poliza"] for f in d["filas"]] == [f"ASI-{s}-0", f"ASI-{s}-1"]
    assert d["modelo"] == "ollama:prueba" and d["respuesta"]


async def test_asistente_ignora_valores_inventados(cliente, monkeypatch, polizas_asistente):
    """Si la IA devuelve campos fuera de la lista permitida, se descartan."""
    s = polizas_asistente

    async def falso(sistema, texto, esquema, adjunto=None):
        return prov.RespuestaIA(_plan(estado="'; DROP TABLE polizas;--", tipo="INVENTADO",
                                      limite=99999, texto=f"ASI-{s}", accion="borrar"), "x")

    monkeypatch.setattr(prov, "generar_json", falso)
    r = await cliente.post("/asistente", json={"pregunta": f"todas las ASI-{s}"}, headers=como("PMO"))
    d = r.json()
    assert d["plan"]["estado"] is None and d["plan"]["tipo"] is None
    assert d["plan"]["limite"] == 50 and d["plan"]["accion"] == "listar"
    assert d["total"] == 3


async def test_asistente_contar_y_sumar(cliente, monkeypatch, polizas_asistente):
    s = polizas_asistente

    async def falso(sistema, texto, esquema, adjunto=None):
        return prov.RespuestaIA(_plan(accion="sumar_valor", texto=f"ASI-{s}"), "x")

    monkeypatch.setattr(prov, "generar_json", falso)
    d = (await cliente.post("/asistente", json={"pregunta": f"cuánto suman las ASI-{s}"}, headers=como("PMO"))).json()
    assert d["suma_valor_asegurado"] == 60_000_000


async def test_asistente_sin_ia_es_503(cliente):
    r = await cliente.post("/asistente", json={"pregunta": "¿qué vence?"}, headers=como("PMO"))
    assert r.status_code == 503


async def test_estado_ia(cliente):
    r = await cliente.get("/ia/estado", headers=como("PMO"))
    assert r.status_code == 200
    assert {p["proveedor"] for p in r.json()["proveedores"]} == {"gemini", "ollama"}


# ── Correcciones a planes de modelos pequeños (Ollama 3B) ────────────────────

def test_plan_descarta_texto_generico_y_cartera_no_pedida():
    from app.services.asistente_service import validar_plan

    p = validar_plan(_plan(texto="pólizas de cumplimiento", estado_cartera="PENDIENTE_REINTEGRO"),
                     "¿Qué pólizas de cumplimiento vencen pronto?")
    assert p["texto"] is None and p["estado_cartera"] is None
    p = validar_plan(_plan(texto="Seguros Faro", estado_cartera="PENDIENTE_REINTEGRO"),
                     "pólizas de seguros faro con reintegro pendiente")
    assert p["texto"] == "Seguros Faro" and p["estado_cartera"] == "PENDIENTE_REINTEGRO"
    # Un texto que no aparece en la pregunta es inventado
    assert validar_plan(_plan(texto="Sura"), "las vencidas")["texto"] is None


def test_plan_con_plazo_ignora_el_estado():
    from app.services.asistente_service import validar_plan

    p = validar_plan(_plan(estado="ACTIVA", vence_en_dias=60), "qué vence en 60 días")
    assert p["estado"] is None and p["vence_en_dias"] == 60


async def test_vigentes_incluye_por_vencer(cliente, monkeypatch, polizas_asistente):
    s = polizas_asistente  # 3 pólizas en BORRADOR: vencen en 5, 20 y 200 días
    lista = (await cliente.get("/polizas/", params={"busqueda": f"ASI-{s}"}, headers=como("PMO"))).json()["items"]
    destino = {f"ASI-{s}-0": "POR_VENCER", f"ASI-{s}-1": "POR_VENCER", f"ASI-{s}-2": "ACTIVA"}
    for p in lista:
        for estado in ("PENDIENTE_REVISION", "ACTIVA", destino[p["numero_poliza"]]):
            if estado != p.get("estado_actual"):
                r = await cliente.patch(f"/polizas/{p['id']}", json={"estado": estado}, headers=como("JURIDICA"))
                assert r.status_code == 200, r.text
                p["estado_actual"] = estado

    async def falso(sistema, texto, esquema, adjunto=None):
        return prov.RespuestaIA(_plan(accion="contar", estado="ACTIVA", texto=f"ASI-{s}"), "x")

    monkeypatch.setattr(prov, "generar_json", falso)
    d = (await cliente.post("/asistente", json={"pregunta": f"cuántas vigentes hay de ASI-{s}"},
                            headers=como("PMO"))).json()
    assert d["total"] == 3


def test_plan_no_acepta_accion_ni_estado_que_la_pregunta_no_pide():
    from app.services.asistente_service import validar_plan

    p = validar_plan(_plan(accion="sumar_valor", estado="ACTIVA", orden="valor", limite=5),
                     "Muéstrame las 5 pólizas de mayor valor")
    assert p["accion"] == "listar" and p["estado"] is None and p["orden"] == "valor"
    p = validar_plan(_plan(accion="sumar_valor", estado="ACTIVA"), "¿Cuánto suman las vigentes?")
    assert p["accion"] == "sumar_valor" and p["estado"] == "ACTIVA"
    p = validar_plan(_plan(accion="contar", estado="VENCIDA"), "¿Cuántas están vencidas?")
    assert p["accion"] == "contar" and p["estado"] == "VENCIDA"


def test_plan_no_acepta_tipo_que_la_pregunta_no_pide():
    from app.services.asistente_service import validar_plan

    assert validar_plan(_plan(tipo="CUMPLIMIENTO", texto="Seguros del Estado"),
                        "pólizas de Seguros del Estado")["tipo"] is None
    assert validar_plan(_plan(tipo="RCE"), "las de responsabilidad civil extracontractual")["tipo"] == "RCE"
    assert validar_plan(_plan(tipo="PAGO_SALARIOS"), "garantías de salarios")["tipo"] == "PAGO_SALARIOS"


async def test_me_activa_la_lectura_con_gemini_u_ollama(cliente, monkeypatch):
    """El botón «Leer PDF» depende de funciones.ia: no solo de la clave de Claude."""
    monkeypatch.setattr(config.settings, "ANTHROPIC_API_KEY", "")
    monkeypatch.setattr(config.settings, "GEMINI_API_KEY", "clave")
    monkeypatch.setattr(config.settings, "IA_PROVEEDORES", "gemini")
    d = (await cliente.get("/me", headers=como("PMO"))).json()
    assert d["funciones"]["ia"] is True and d["funciones"]["ia_proveedores"] == ["gemini"]
    monkeypatch.setattr(config.settings, "GEMINI_API_KEY", "")
    assert (await cliente.get("/me", headers=como("PMO"))).json()["funciones"]["ia"] is False
    monkeypatch.setattr(config.settings, "IA_PROVEEDORES", "gemini,ollama")
    assert (await cliente.get("/me", headers=como("PMO"))).json()["funciones"]["ia"] is True
