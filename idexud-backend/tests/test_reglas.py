"""Pruebas de las reglas de negocio puras (sin base de datos)."""

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.models.poliza import EstadoPoliza, TipoPoliza
from app.services import alertas_service, cobertura_service, documentos_service, ia_service, riesgo_service
from app.services.cobertura_service import Requisito

PROYECTO = SimpleNamespace(
    id=1, numero_interno=100, numero_externo="CT-045-2026", nombre="Interventoría",
    entidad_contratante="IDU", estado="EN EJECUCION", valor_vigente=Decimal("1000000000"),
    fecha_fin_vigente=date(2027, 6, 30),
)
CUMPLIMIENTO = [Requisito("CUMPLIMIENTO", 10, 6, False)]


def poliza(valor, hasta, estado=EstadoPoliza.ACTIVA, tipo=TipoPoliza.CUMPLIMIENTO):
    return SimpleNamespace(id=1, numero_poliza="P-1", tipo=tipo, estado=estado, valor_asegurado=Decimal(valor), vigencia_hasta=hasta)


def semaforo(polizas, **kw):
    return cobertura_service.evaluar(PROYECTO, CUMPLIMIENTO, polizas, **kw)


class TestCobertura:
    def test_sin_poliza_es_rojo(self):
        assert semaforo([]).semaforo == "ROJO"

    def test_cubre_valor_y_plazo_es_verde(self):
        assert semaforo([poliza(100_000_000, date(2027, 12, 31))]).semaforo == "VERDE"

    def test_valor_insuficiente_es_amarillo(self):
        r = semaforo([poliza(50_000_000, date(2027, 12, 31))])
        assert r.semaforo == "AMARILLO"
        assert "Cubre" in r.amparos[0].problemas[0]

    def test_vigencia_corta_es_amarillo(self):
        # debe cubrir fin del contrato + 6 meses = 2027-12-30
        assert semaforo([poliza(100_000_000, date(2027, 9, 1))]).semaforo == "AMARILLO"

    def test_poliza_anulada_no_cuenta(self):
        assert semaforo([poliza(100_000_000, date(2027, 12, 31), EstadoPoliza.ANULADA)]).semaforo == "ROJO"

    def test_simular_prorroga_cambia_el_resultado(self):
        polizas = [poliza(100_000_000, date(2027, 12, 31))]
        assert semaforo(polizas).semaforo == "VERDE"
        assert semaforo(polizas, fin_contrato=date(2028, 6, 30)).semaforo == "AMARILLO"
        assert semaforo(polizas, valor_contrato=Decimal("2000000000")).semaforo == "AMARILLO"


class TestAlertas:
    @pytest.mark.parametrize("dias,esperado", [(90, 90), (45, 60), (30, 30), (7, 7), (0, 7), (120, None)])
    def test_umbral(self, dias, esperado):
        assert alertas_service._umbral(dias, [90, 60, 30, 15, 7]) == esperado

    def test_correos_en_texto_libre(self):
        assert alertas_service._correos("Ana <ana@ud.edu.co>; pedro@x.com, no-es-correo") == [
            "ana@ud.edu.co", "pedro@x.com"]


class TestRiesgo:
    def test_nivel(self):
        assert [riesgo_service._nivel(p) for p in (90, 50, 30, 5)] == ["CRITICO", "ALTO", "MEDIO", "BAJO"]

    def test_vencida_pesa_mas(self):
        assert riesgo_service._factor_vencimiento(-3) > riesgo_service._factor_vencimiento(40) > 0
        assert riesgo_service._factor_vencimiento(365) == 0


class TestDocumentos:
    def test_detecta_por_contenido_no_por_extension(self):
        assert documentos_service.detectar_tipo(b"%PDF-1.7 ...")[0] == "application/pdf"
        assert documentos_service.detectar_tipo(b"\x89PNG\r\n\x1a\n...")[0] == "image/png"
        assert documentos_service.detectar_tipo(b"MZ\x90\x00 ejecutable") is None


class TestEmparejamientoIA:
    OPCIONES = [(1, "Seguros del Estado S.A.", "860.009.578-6"), (2, "Compañía Mundial de Seguros", "860037013")]

    def test_por_nit(self):
        assert ia_service.mejor_coincidencia("otro nombre", "860009578-6", self.OPCIONES) == 1

    def test_por_nombre(self):
        assert ia_service.mejor_coincidencia("MUNDIAL DE SEGUROS S.A.", "", self.OPCIONES) == 2

    def test_sin_coincidencia(self):
        assert ia_service.mejor_coincidencia("Aseguradora Inventada", "", self.OPCIONES) is None
