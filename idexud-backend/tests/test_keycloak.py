"""Validación de tokens Keycloak (N-02) con llaves RSA generadas en la prueba."""

import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.api import deps

LLAVE = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTRA_LLAVE = rsa.generate_private_key(public_exponent=65537, key_size=2048)
URL, REALM, CLIENTE = "https://sso.test", "udistrital", "idexud-frontend"
ISSUER = f"{URL}/realms/{REALM}"


@pytest.fixture(autouse=True)
def keycloak(monkeypatch):
    monkeypatch.setattr(deps.settings, "AUTH_MODE", "keycloak")
    monkeypatch.setattr(deps.settings, "KEYCLOAK_URL", URL)
    monkeypatch.setattr(deps.settings, "KEYCLOAK_REALM", REALM)
    monkeypatch.setattr(deps.settings, "KEYCLOAK_CLIENT_ID", CLIENTE)
    jwks = SimpleNamespace(get_signing_key_from_jwt=lambda _t: SimpleNamespace(key=LLAVE.public_key()))
    monkeypatch.setattr(deps, "_jwks_client", lambda: jwks)


def token(roles=("idexud-juridica",), llave=LLAVE, **cambios):
    payload = {"iss": ISSUER, "azp": CLIENTE, "sub": "u1", "email": "ana@udistrital.edu.co",
               "name": "Ana Pérez", "exp": int(time.time()) + 300, "realm_access": {"roles": list(roles)}}
    payload.update(cambios)
    return {"Authorization": f"Bearer {jwt.encode(payload, llave, algorithm='RS256')}"}


async def test_token_valido_trae_usuario_y_rol(cliente):
    r = await cliente.get("/me", headers=token())
    assert r.status_code == 200, r.text
    assert r.json()["email"] == "ana@udistrital.edu.co"
    assert r.json()["roles"] == ["JURIDICA"]


async def test_el_header_de_rol_demo_se_ignora(cliente):
    h = token(roles=("idexud-financiera",)) | {"X-Dev-Rol": "ADMIN"}
    assert (await cliente.get("/auditoria", headers=h)).status_code == 403


@pytest.mark.parametrize("caso,headers", [
    ("vencido", lambda: token(exp=int(time.time()) - 10)),
    ("otro emisor", lambda: token(iss="https://malicioso/realms/x")),
    ("firma falsa", lambda: token(llave=OTRA_LLAVE)),
    ("otro cliente", lambda: token(azp="otra-app")),
])
async def test_tokens_invalidos_dan_401(cliente, caso, headers):
    assert (await cliente.get("/polizas/", headers=headers())).status_code == 401, caso


async def test_rol_insuficiente_da_403(cliente):
    r = await cliente.post("/polizas/", json={}, headers=token(roles=("idexud-financiera",)))
    assert r.status_code == 403
