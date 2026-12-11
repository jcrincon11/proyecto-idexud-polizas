"""Datos de demostración: solo en bases *_demo, repetibles y borrables sin
tocar lo real."""

from datetime import date, timedelta

import pytest
from sqlalchemy import func, select

from app.core.config import Settings
from app.demo.cargar import borrar_datos_demo, cargar_datos_demo, verificar_base_demo
from app.models.poliza import EstadoCartera, Poliza
from tests.conftest import como


@pytest.mark.parametrize("url", [
    "postgresql+asyncpg://u:p@db:5432/idexud_polizas",
    "postgresql+asyncpg://u:p@db:5432/idexud_polizas_test",
    "postgresql+asyncpg://u:p@db:5432/idexud_demo_real",
])
def test_se_niega_fuera_de_una_base_demo(url):
    with pytest.raises(SystemExit):
        verificar_base_demo(url)


def test_acepta_base_demo():
    verificar_base_demo("postgresql+asyncpg://u:p@db:5432/idexud_polizas_demo")


def test_modo_demo_apaga_el_correo():
    assert Settings(MODO_DEMO=True, MAIL_ENABLED=True).MAIL_ENABLED is False
    assert Settings(MODO_DEMO=False, MAIL_ENABLED=True).MAIL_ENABLED is True


async def _contar(db, condicion=None):
    q = select(func.count(Poliza.id))
    if condicion is not None:
        q = q.where(condicion)
    return (await db.execute(q)).scalar_one()


async def test_carga_repetible_y_borrado_solo_de_lo_ficticio(cliente):
    from app.db.session import AsyncSessionLocal

    # Una póliza "real" que no debe tocarse
    h = como("JURIDICA")
    a = await cliente.post("/aseguradoras/", json={"nombre": "Aseg real demo-test", "nit": "111222333"}, headers=h)
    c = await cliente.post("/contratistas/", json={"nombre_razon_social": "Contr real demo-test",
                                                   "numero_identificacion": "444555666"}, headers=h)
    hoy = date.today()
    r = await cliente.post("/polizas/", headers=h, json={
        "numero_poliza": "REAL-0001", "tipo": "CUMPLIMIENTO",
        "vigencia_desde": str(hoy - timedelta(days=10)), "vigencia_hasta": str(hoy + timedelta(days=100)),
        "valor_asegurado": "1000000", "aseguradora_id": a.json()["id"], "contratista_id": c.json()["id"]})
    assert r.status_code == 201, r.text

    async with AsyncSessionLocal() as db:
        reales = await _contar(db, ~Poliza.numero_poliza.like("DEMO-%"))
        resumen = await cargar_datos_demo(db)
        await db.commit()
        demo = await _contar(db, Poliza.numero_poliza.like("DEMO-%"))
        assert demo == resumen["polizas"] >= 20

        # Hay de todo: críticas, vencidas y cartera pendiente
        criticas = await _contar(db, Poliza.numero_poliza.like("DEMO-%")
                                 & Poliza.vigencia_hasta.between(hoy, hoy + timedelta(days=7)))
        vencidas = await _contar(db, Poliza.numero_poliza.like("DEMO-%") & (Poliza.vigencia_hasta < hoy))
        pendientes = await _contar(db, Poliza.numero_poliza.like("DEMO-%")
                                   & (Poliza.estado_cartera == EstadoCartera.PENDIENTE_REINTEGRO))
        assert criticas >= 3 and vencidas >= 3 and pendientes >= 3

        # Cargar otra vez no duplica
        await cargar_datos_demo(db)
        await db.commit()
        assert await _contar(db, Poliza.numero_poliza.like("DEMO-%")) == demo

        # Borrar deja intacto lo real
        await borrar_datos_demo(db)
        await db.commit()
        assert await _contar(db, Poliza.numero_poliza.like("DEMO-%")) == 0
        assert await _contar(db, ~Poliza.numero_poliza.like("DEMO-%")) == reales
