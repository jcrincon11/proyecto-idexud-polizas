"""Listado de pólizas: el orden se aplica en el servidor sobre TODAS las
pólizas, no solo sobre la página que se ve (bug encontrado al revisar la UI:
el orden se hacía en el navegador sobre las 20 filas de la página actual)."""

import uuid
from datetime import date, timedelta

import pytest

from tests.conftest import como

HOY = date.today()


@pytest.fixture
async def tres_polizas(cliente):
    h = como("JURIDICA")
    s = uuid.uuid4().hex[:8]
    a = await cliente.post("/aseguradoras/", json={"nombre": f"Aseg orden {s}", "nit": f"7{s}"}, headers=h)
    c = await cliente.post("/contratistas/", json={"nombre_razon_social": f"Contr orden {s}",
                                                   "numero_identificacion": f"6{s}"}, headers=h)
    ids = []
    for i, valor in enumerate(["5000000", "900000000", "70000000"]):
        r = await cliente.post("/polizas/", headers=h, json={
            "numero_poliza": f"ORD-{s}-{i}", "tipo": "CUMPLIMIENTO",
            "vigencia_desde": str(HOY - timedelta(days=100)),
            "vigencia_hasta": str(HOY + timedelta(days=50 - i * 10)),
            "valor_asegurado": valor,
            "aseguradora_id": a.json()["id"], "contratista_id": c.json()["id"],
        })
        assert r.status_code == 201, r.text
        ids.append(r.json()["id"])
    return s, ids


async def _listar(cliente, **params):
    r = await cliente.get("/polizas/", params={"por_pagina": 100, **params}, headers=como("PMO"))
    assert r.status_code == 200, r.text
    return r.json()["items"]


async def test_ordenar_por_valor_en_servidor(cliente, tres_polizas):
    s, _ = tres_polizas
    items = await _listar(cliente, busqueda=f"ORD-{s}", ordenar="valor")
    valores = [float(p["valor_asegurado"]) for p in items]
    assert valores == [900000000, 70000000, 5000000]


async def test_primera_pagina_trae_la_de_mayor_valor(cliente, tres_polizas):
    """Con 1 por página, la página 1 debe traer la mayor de todas, no de la página."""
    s, _ = tres_polizas
    r = await cliente.get("/polizas/", headers=como("PMO"),
                          params={"busqueda": f"ORD-{s}", "ordenar": "valor", "por_pagina": 1, "pagina": 1})
    assert r.json()["paginas"] == 3
    assert float(r.json()["items"][0]["valor_asegurado"]) == 900000000


async def test_ordenar_reciente_y_antigua(cliente, tres_polizas):
    s, ids = tres_polizas
    assert [p["id"] for p in await _listar(cliente, busqueda=f"ORD-{s}", ordenar="reciente")] == ids[::-1]
    assert [p["id"] for p in await _listar(cliente, busqueda=f"ORD-{s}", ordenar="antigua")] == ids


async def test_ordenar_por_vencimiento(cliente, tres_polizas):
    s, ids = tres_polizas
    assert [p["id"] for p in await _listar(cliente, busqueda=f"ORD-{s}", ordenar="vencimiento")] == ids[::-1]


async def test_ordenar_por_progreso_no_falla(cliente, tres_polizas):
    s, _ = tres_polizas
    assert len(await _listar(cliente, busqueda=f"ORD-{s}", ordenar="progreso")) == 3


async def test_orden_invalido_es_422(cliente):
    r = await cliente.get("/polizas/", params={"ordenar": "cualquiera"}, headers=como("PMO"))
    assert r.status_code == 422


def test_numero_de_poliza_con_guiones_es_valido():
    """E-30: los números de Seguros del Estado son dígitos con guiones."""
    import pytest
    from pydantic import ValidationError

    from app.schemas.poliza import PolizaCreate

    campos = {"tipo": "CUMPLIMIENTO", "vigencia_desde": "2026-11-01", "vigencia_hasta": "2027-05-01",
              "valor_asegurado": "25000000", "aseguradora_id": 1, "contratista_id": 1}
    assert PolizaCreate(numero_poliza="21-44-101999888", **campos).numero_poliza == "21-44-101999888"
    with pytest.raises(ValidationError):
        PolizaCreate(numero_poliza="21441019998", **campos)
