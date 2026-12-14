"""E-25: la cartera es el reintegro de la PRIMA. La lista y el resumen deben
usar el mismo valor (antes la lista mostraba el valor asegurado y el resumen
sumaba la prima, y no coincidían)."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

from tests.conftest import como

HOY = date.today()


async def _poliza_con_prima(cliente, asegurado: str, prima: str) -> int:
    h = como("JURIDICA")
    s = uuid.uuid4().hex[:8]
    a = await cliente.post("/aseguradoras/", json={"nombre": f"Aseg cartera {s}", "nit": f"5{s}"}, headers=h)
    c = await cliente.post("/contratistas/", json={"nombre_razon_social": f"Contr cartera {s}",
                                                   "numero_identificacion": f"4{s}"}, headers=h)
    r = await cliente.post("/polizas/", headers=h, json={
        "numero_poliza": f"CART-{s}", "tipo": "CUMPLIMIENTO",
        "vigencia_desde": str(HOY - timedelta(days=30)), "vigencia_hasta": str(HOY + timedelta(days=200)),
        "valor_asegurado": asegurado, "valor_prima": prima,
        "aseguradora_id": a.json()["id"], "contratista_id": c.json()["id"],
    })
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    r = await cliente.patch(f"/cartera/{pid}", json={"estado_cartera": "PENDIENTE_REINTEGRO"},
                            headers=como("FINANCIERA"))
    assert r.status_code == 200, r.text
    return pid


async def test_lista_de_cartera_muestra_la_prima(cliente):
    pid = await _poliza_con_prima(cliente, asegurado="300000000", prima="1250000")
    r = await cliente.get(f"/cartera/{pid}", headers=como("FINANCIERA"))
    assert Decimal(r.json()["valor_poliza"]) == Decimal("1250000")


async def test_lista_y_resumen_suman_lo_mismo(cliente):
    await _poliza_con_prima(cliente, asegurado="80000000", prima="640000")
    lista = (await cliente.get("/cartera/", params={"estado": "PENDIENTE_REINTEGRO", "por_pagina": 100},
                               headers=como("FINANCIERA"))).json()["items"]
    resumen = (await cliente.get("/cartera/resumen", headers=como("FINANCIERA"))).json()
    assert sum(Decimal(i["valor_poliza"]) for i in lista) == Decimal(resumen["gran_total_pendiente"])
