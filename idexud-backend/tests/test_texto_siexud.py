"""E-26: reparar texto con doble codificación que llega de la API SIEXUD."""

from app.services.integracion_siexud import _mapear_proyecto, reparar_texto


def test_repara_doble_codificacion():
    assert reparar_texto("ConstrucciÃ³n de aulas") == "Construcción de aulas"
    assert reparar_texto("Contrato NÂº 45") == "Contrato Nº 45"
    assert reparar_texto("DIRECCIÃ“N Y CAPACITACIÃ“N") == "DIRECCIÓN Y CAPACITACIÓN"


def test_no_toca_texto_correcto_ni_mezclado():
    assert reparar_texto("Educación y Gestión") == "Educación y Gestión"
    assert reparar_texto("Educación y GestiÃ³n") == "Educación y Gestión"
    assert reparar_texto(None) is None
    assert reparar_texto("") == ""


def test_caracter_perdido_queda_como_uno_solo():
    # "ï¿½" es un carácter ya perdido en el origen: no se adivina, pero se
    # muestra como un único "�" en lugar de tres letras raras.
    assert reparar_texto("RECUPERACIï¿½N") == "RECUPERACI�N"


def test_mapear_proyecto_repara_campos_de_texto():
    p = _mapear_proyecto({"numero_interno": 1, "nombre": "GestiÃ³n", "objeto": "AdecuaciÃ³n",
                          "entidad_contratante": "SecretarÃ\xada", "supervisor": "MarÃ\xada"})
    assert (p["nombre"], p["objeto"], p["entidad_contratante"], p["supervisor"]) == \
        ("Gestión", "Adecuación", "Secretaría", "María")
