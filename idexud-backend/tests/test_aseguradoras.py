"""Aseguradoras: editar se guarda en la base, los duplicados dan 409 y no se
puede borrar una aseguradora con pólizas (bug encontrado al instalar ESLint:
la edición solo cambiaba la pantalla y se perdía al recargar)."""

import uuid
from datetime import date, timedelta

import pytest

from tests.conftest import como

H = como("JURIDICA")


@pytest.fixture
async def aseguradora(cliente):
    s = uuid.uuid4().hex[:8]
    r = await cliente.post("/aseguradoras/", json={"nombre": f"Aseg edit {s}", "nit": f"4{s}"}, headers=H)
    assert r.status_code == 201, r.text
    return r.json()


async def test_editar_se_guarda(cliente, aseguradora):
    r = await cliente.put(f"/aseguradoras/{aseguradora['id']}", headers=H, json={
        "nombre": aseguradora["nombre"] + " SA", "nit": aseguradora["nit"],
        "contacto_nombre": "Ana Pérez", "contacto_email": "ana@aseg.co", "contacto_telefono": "3001234567",
    })
    assert r.status_code == 200, r.text
    lista = (await cliente.get("/aseguradoras", headers=H)).json()
    guardada = next(a for a in lista if a["id"] == aseguradora["id"])
    assert guardada["nombre"] == aseguradora["nombre"] + " SA"
    assert guardada["contacto_nombre"] == "Ana Pérez"
    assert guardada["contacto_email"] == "ana@aseg.co"


async def test_editar_inexistente_es_404(cliente):
    r = await cliente.put("/aseguradoras/999999", headers=H, json={"nombre": "Nadie", "nit": "1234567"})
    assert r.status_code == 404


async def test_editar_con_nit_de_otra_es_409(cliente, aseguradora):
    s = uuid.uuid4().hex[:8]
    otra = (await cliente.post("/aseguradoras/", json={"nombre": f"Otra {s}", "nit": f"5{s}"}, headers=H)).json()
    r = await cliente.put(f"/aseguradoras/{aseguradora['id']}", headers=H,
                          json={"nombre": aseguradora["nombre"], "nit": otra["nit"]})
    assert r.status_code == 409


async def test_editar_requiere_rol(cliente, aseguradora):
    r = await cliente.put(f"/aseguradoras/{aseguradora['id']}", headers=como("FINANCIERA"),
                          json={"nombre": "X", "nit": "1234567"})
    assert r.status_code == 403


async def test_crear_duplicada_es_409_no_500(cliente, aseguradora):
    r = await cliente.post("/aseguradoras/", headers=H,
                           json={"nombre": aseguradora["nombre"], "nit": "1" + aseguradora["nit"]})
    assert r.status_code == 409
    r = await cliente.post("/aseguradoras/", headers=H,
                           json={"nombre": aseguradora["nombre"] + " bis", "nit": aseguradora["nit"]})
    assert r.status_code == 409


async def test_borrar_con_polizas_es_409(cliente, aseguradora):
    s = uuid.uuid4().hex[:8]
    c = await cliente.post("/contratistas/", headers=H, json={"nombre_razon_social": f"Contr {s}",
                                                             "numero_identificacion": f"2{s}"})
    hoy = date.today()
    p = await cliente.post("/polizas/", headers=H, json={
        "numero_poliza": f"ASEG-{s}", "tipo": "CUMPLIMIENTO",
        "vigencia_desde": str(hoy - timedelta(days=10)), "vigencia_hasta": str(hoy + timedelta(days=100)),
        "valor_asegurado": "1000000", "aseguradora_id": aseguradora["id"], "contratista_id": c.json()["id"],
    })
    assert p.status_code == 201, p.text
    r = await cliente.delete(f"/aseguradoras/{aseguradora['id']}", headers=como("ADMIN"))
    assert r.status_code == 409
    assert "póliza" in r.json()["detail"].lower()


async def test_contratista_duplicado_es_409_no_500(cliente):
    s = uuid.uuid4().hex[:8]
    datos = {"nombre_razon_social": f"Contr dup {s}", "numero_identificacion": f"3{s}"}
    assert (await cliente.post("/contratistas/", headers=H, json=datos)).status_code == 201
    r = await cliente.post("/contratistas/", headers=H, json={**datos, "nombre_razon_social": "Otro"})
    assert r.status_code == 409
