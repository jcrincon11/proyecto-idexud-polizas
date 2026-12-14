"""
Configuración de pruebas.

Usa una base de datos aparte (<base>_test) en el mismo servidor PostgreSQL,
la crea si no existe y le aplica las migraciones de Alembic. Nunca toca la
base de datos de trabajo.
"""

import asyncio
import os
from pathlib import Path

os.environ.update({
    "AUTH_MODE": "dev",
    "SCHEDULER_ENABLED": "false",
    "MAIL_ENABLED": "false",
    "ANTHROPIC_API_KEY": "",
    # Las pruebas nunca llaman a una IA real (ni la nube ni el Ollama del PC)
    "GEMINI_API_KEY": "",
    "OLLAMA_URL": "http://127.0.0.1:9",
    "IA_PROVEEDORES": "gemini,ollama",
    "AMBIENTE": "development",
})

from app.core import config  # noqa: E402

_base = config.settings.DATABASE_URL
_nombre = _base.rsplit("/", 1)[1].split("?")[0]
if not _nombre.endswith("_test"):
    os.environ["DATABASE_URL"] = _base.rsplit("/", 1)[0] + f"/{_nombre}_test"
config.settings = config.Settings()
URL_PRUEBAS = config.settings.DATABASE_URL
assert URL_PRUEBAS.endswith("_test"), "Las pruebas solo corren sobre una base *_test"

import asyncpg  # noqa: E402
import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]


async def _crear_base():
    from sqlalchemy.engine import make_url

    url = make_url(URL_PRUEBAS)
    conn = await asyncpg.connect(user=url.username, password=url.password, host=url.host,
                                 port=url.port or 5432, database="postgres")
    try:
        await conn.execute(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)')
        await conn.execute(f'CREATE DATABASE "{url.database}"')
    finally:
        await conn.close()


@pytest.fixture(scope="session", autouse=True)
def base_de_pruebas():
    asyncio.run(_crear_base())
    cfg = Config(str(RAIZ / "alembic.ini"))
    cfg.set_main_option("script_location", str(RAIZ / "alembic"))
    command.upgrade(cfg, "head")
    yield


@pytest.fixture
async def cliente():
    from app.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test/api/v1") as c:
        yield c


def como(rol: str) -> dict:
    return {"X-Dev-Rol": rol}
