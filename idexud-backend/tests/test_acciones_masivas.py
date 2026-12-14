"""N-14: acciones masivas sobre varias pólizas seleccionadas en el listado."""

import io
import uuid
from datetime import date, timedelta

import openpyxl
import pytest

from tests.conftest import como

HOY = date.today()


@pytest.fixture
async def polizas_con_y_sin_corredor(cliente):
    h = como("JURIDICA")
    s = uuid.uuid4().hex[:8].upper()
    a = await cliente.post("/aseguradoras/", json={"nombre": f"Aseg masiva {s}", "nit": f"3{s}"}, headers=h)
    c = await cliente.post("/contratistas/", json={"nombre_razon_social": f"Contr masiva {s}",
                                                   "numero_identificacion": f"2{s}"}, headers=h)
    cor = await cliente.post("/corredores", headers=como("ADMIN"), json={
        "nombre_corredor": f"Corredor {s}", "empresa": f"Empresa {s}",
        "email_principal": f"corredor{s}@ejemplo.test", "telefono_principal": "3000000000"})
    assert cor.status_code == 201, cor.text
    ids = []
    for i, corredor_id in enumerate([cor.json()["id"], cor.json()["id"], None]):
        r = await cliente.post("/polizas/", headers=h, json={
            "numero_poliza": f"MAS-{s}-{i}", "tipo": "CUMPLIMIENTO",
            "vigencia_desde": str(HOY - timedelta(days=100)), "vigencia_hasta": str(HOY + timedelta(days=20)),
            "valor_asegurado": "50000000", "aseguradora_id": a.json()["id"],
            "contratista_id": c.json()["id"], "corredor_id": corredor_id})
        assert r.status_code == 201, r.text
        ids.append(r.json()["id"])
    return s, ids


async def test_excel_solo_con_las_seleccionadas(cliente, polizas_con_y_sin_corredor):
    s, ids = polizas_con_y_sin_corredor
    r = await cliente.get("/reportes/excel", params=[("ids", ids[0]), ("ids", ids[2])], headers=como("PMO"))
    assert r.status_code == 200
    ws = openpyxl.load_workbook(io.BytesIO(r.content)).active
    numeros = [fila[0] for fila in ws.iter_rows(min_row=2, values_only=True) if fila[0]]
    assert sorted(numeros) == sorted([f"MAS-{s}-0", f"MAS-{s}-2"])


async def test_excel_sin_ids_exporta_todo(cliente, polizas_con_y_sin_corredor):
    s, _ = polizas_con_y_sin_corredor
    r = await cliente.get("/reportes/excel", headers=como("PMO"))
    ws = openpyxl.load_workbook(io.BytesIO(r.content)).active
    numeros = {fila[0] for fila in ws.iter_rows(min_row=2, values_only=True)}
    assert {f"MAS-{s}-0", f"MAS-{s}-1", f"MAS-{s}-2"} <= numeros


async def test_pedir_documento_en_bloque(cliente, polizas_con_y_sin_corredor):
    s, ids = polizas_con_y_sin_corredor
    r = await cliente.post("/polizas/enlaces-corredor", headers=como("JURIDICA"),
                           json={"ids": ids, "dias_vigencia": 5, "mensaje": "Renovación anual"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert sorted(e["poliza_id"] for e in d["enviados"]) == sorted(ids[:2])
    assert [x["numero_poliza"] for x in d["sin_corredor"]] == [f"MAS-{s}-2"]
    assert all(e["url"].count("/portal/") == 1 for e in d["enviados"])


async def test_pedir_documento_en_bloque_requiere_rol(cliente, polizas_con_y_sin_corredor):
    _, ids = polizas_con_y_sin_corredor
    r = await cliente.post("/polizas/enlaces-corredor", headers=como("FINANCIERA"), json={"ids": ids})
    assert r.status_code == 403


@pytest.mark.parametrize("ids", [[], list(range(1, 202))])
async def test_pedir_documento_en_bloque_limites(cliente, ids):
    r = await cliente.post("/polizas/enlaces-corredor", headers=como("JURIDICA"), json={"ids": ids})
    assert r.status_code == 422
