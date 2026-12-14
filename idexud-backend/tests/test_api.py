"""Pruebas de la API completa sobre la base de pruebas."""

import uuid
from datetime import date, timedelta

import pytest

from app.api import deps
from tests.conftest import como

HOY = date.today()


async def test_health(cliente):
    r = await cliente.get("http://test/health")
    assert r.status_code == 200
    assert r.json()["base_de_datos"] == "ok"


class TestAutenticacion:
    async def test_modo_keycloak_sin_token_es_401(self, cliente, monkeypatch):
        monkeypatch.setattr(deps.settings, "AUTH_MODE", "keycloak")
        r = await cliente.get("/polizas/")
        assert r.status_code == 401

    async def test_token_invalido_es_401(self, cliente, monkeypatch):
        monkeypatch.setattr(deps.settings, "AUTH_MODE", "keycloak")
        r = await cliente.get("/polizas/", headers={"Authorization": "Bearer no.es.jwt"})
        assert r.status_code == 401

    async def test_me_refleja_el_rol(self, cliente):
        r = await cliente.get("/me", headers=como("FINANCIERA"))
        assert r.status_code == 200
        assert "FINANCIERA" in r.json()["roles"]
        assert isinstance(r.json()["funciones"]["ia"], bool)  # detalle en test_ia.py

    @pytest.mark.parametrize("rol,esperado", [("FINANCIERA", 403), ("PMO", 403), ("JURIDICA", 200), ("ADMIN", 200)])
    async def test_auditoria_solo_juridica_y_admin(self, cliente, rol, esperado):
        assert (await cliente.get("/auditoria", headers=como(rol))).status_code == esperado

    async def test_financiera_no_crea_polizas(self, cliente):
        r = await cliente.post("/polizas/", json={}, headers=como("FINANCIERA"))
        assert r.status_code == 403


@pytest.fixture
async def poliza(cliente):
    """Crea aseguradora, contratista y póliza como JURÍDICA."""
    # uuid y no id(cliente): Python reutiliza ids entre pruebas y el NIT chocaba (falló en CI)
    sufijo = str(uuid.uuid4().int)[:8]
    h = como("JURIDICA")
    a = await cliente.post("/aseguradoras/", json={"nombre": f"Aseguradora {sufijo}", "nit": f"9{sufijo}"}, headers=h)
    c = await cliente.post("/contratistas/", json={"nombre_razon_social": f"Contratista {sufijo}",
                                                   "numero_identificacion": f"8{sufijo}"}, headers=h)
    assert a.status_code == 201, a.text
    assert c.status_code == 201, c.text
    p = await cliente.post("/polizas/", headers=h, json={
        "numero_poliza": f"TEST-{sufijo}", "tipo": "CUMPLIMIENTO",
        "vigencia_desde": str(HOY - timedelta(days=300)), "vigencia_hasta": str(HOY + timedelta(days=10)),
        "valor_asegurado": "150000000", "aseguradora_id": a.json()["id"], "contratista_id": c.json()["id"],
    })
    assert p.status_code == 201, p.text
    return p.json()


class TestPolizas:
    async def test_crear_y_consultar(self, cliente, poliza):
        r = await cliente.get(f"/polizas/{poliza['id']}", headers=como("PMO"))
        assert r.status_code == 200
        assert r.json()["numero_poliza"] == poliza["numero_poliza"]

    async def test_vigencia_invertida_es_422(self, cliente, poliza):
        r = await cliente.post("/polizas/", headers=como("JURIDICA"), json={
            "numero_poliza": "TEST-INV", "tipo": "RCE", "vigencia_desde": "2026-12-31",
            "vigencia_hasta": "2026-01-01", "valor_asegurado": "1", "aseguradora_id": poliza["aseguradora_id"],
            "contratista_id": poliza["contratista_id"]})
        assert r.status_code == 422

    async def test_numero_duplicado_es_409(self, cliente, poliza):
        r = await cliente.post("/polizas/", headers=como("JURIDICA"), json={
            "numero_poliza": poliza["numero_poliza"], "tipo": "CUMPLIMIENTO",
            "vigencia_desde": poliza["vigencia_desde"], "vigencia_hasta": poliza["vigencia_hasta"],
            "valor_asegurado": "1", "aseguradora_id": poliza["aseguradora_id"],
            "contratista_id": poliza["contratista_id"]})
        assert r.status_code == 409

    async def test_transicion_invalida_se_rechaza(self, cliente, poliza):
        r = await cliente.patch(f"/polizas/{poliza['id']}", json={"estado": "RENOVADA"}, headers=como("JURIDICA"))
        assert r.status_code in (409, 422)

    async def test_historial_registra_la_creacion(self, cliente, poliza):
        r = await cliente.get(f"/polizas/{poliza['id']}/historial", headers=como("PMO"))
        assert r.status_code == 200
        eventos = r.json() if isinstance(r.json(), list) else r.json().get("items", [])
        assert any(e["accion"] == "CREAR" for e in eventos)


class TestDocumentos:
    async def test_rechaza_ejecutable_disfrazado(self, cliente, poliza):
        r = await cliente.post(f"/polizas/{poliza['id']}/documentos", headers=como("JURIDICA"),
                               data={"tipo": "POLIZA"},
                               files={"archivo": ("poliza.pdf", b"MZ\x90\x00malicioso", "application/pdf")})
        assert r.status_code == 415

    async def test_sube_y_descarga_pdf(self, cliente, poliza):
        pdf = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
        r = await cliente.post(f"/polizas/{poliza['id']}/documentos", headers=como("JURIDICA"),
                               data={"tipo": "POLIZA"}, files={"archivo": ("p.pdf", pdf, "application/pdf")})
        assert r.status_code == 201, r.text
        d = await cliente.get(f"/documentos/{r.json()['id']}/descargar", headers=como("PMO"))
        assert d.status_code == 200
        assert d.content == pdf


class TestAlertas:
    async def test_ciclo_marca_por_vencer_y_crea_alertas(self, cliente, poliza):
        for estado in ("PENDIENTE_REVISION", "ACTIVA"):
            e = await cliente.patch(f"/polizas/{poliza['id']}", json={"estado": estado}, headers=como("JURIDICA"))
            assert e.status_code == 200, e.text
        r = await cliente.post("/admin/scheduler/alertas/ejecutar", headers=como("ADMIN"))
        assert r.status_code == 200, r.text
        p = await cliente.get(f"/polizas/{poliza['id']}", headers=como("PMO"))
        assert p.json()["estado"] == "POR_VENCER"
        alertas = await cliente.get("/alertas", params={"poliza_id": poliza["id"]}, headers=como("ADMIN"))
        assert alertas.status_code == 200
        assert alertas.json()["total"] >= 1

    async def test_ciclo_solo_admin(self, cliente):
        r = await cliente.post("/admin/scheduler/alertas/ejecutar", headers=como("PMO"))
        assert r.status_code == 403


async def test_lectura_ia_sin_clave_es_503(cliente):
    pdf = b"%PDF-1.4\n%%EOF"
    r = await cliente.post("/polizas/extraer-pdf", headers=como("JURIDICA"),
                           files={"archivo": ("p.pdf", pdf, "application/pdf")})
    assert r.status_code == 503


GETS = ["/polizas/", "/polizas/dashboard/stats", "/aseguradoras", "/contratistas/", "/corredores",
        "/cartera/", "/cartera/resumen", "/solicitudes", "/proyectos", "/alertas", "/alertas/stats",
        "/admin/scheduler", "/configuracion", "/dashboard/ejecutivo", "/cobertura", "/riesgo",
        "/siniestros", "/secop/hallazgos", "/mapa/departamentos", "/buscar?q=test",
        "/reportes/excel", "/reportes/informe.pdf", "/calendario/vencimientos.ics"]


@pytest.mark.parametrize("ruta", GETS)
async def test_lecturas_responden(cliente, ruta):
    r = await cliente.get(ruta, headers=como("ADMIN"))
    assert r.status_code == 200, f"{ruta}: {r.status_code} {r.text[:200]}"


async def test_informe_mensual_se_envia_con_pdf_adjunto(cliente, monkeypatch, tmp_path):
    from app.core.config import settings

    monkeypatch.setattr(settings, "MAIL_DESTINATARIOS_ADMIN", "direccion@udistrital.edu.co")
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    r = await cliente.post("/admin/scheduler/informe_mensual/ejecutar", headers=como("ADMIN"))
    assert r.status_code == 200, r.text
    adjuntos = list((tmp_path / "bandeja_salida").glob("*.pdf"))
    assert len(adjuntos) == 1
    assert adjuntos[0].read_bytes().startswith(b"%PDF")
    html = next((tmp_path / "bandeja_salida").glob("*.html")).read_text(encoding="utf-8")
    assert "direccion@udistrital.edu.co" in html


async def test_informe_pdf_en_espanol():
    from datetime import date

    from app.services.informe_service import periodo

    assert periodo(date(2026, 12, 10)) == "Diciembre 2026"
