# Sistema de Gestión de Pólizas — IDEXUD

Sistema de seguimiento de pólizas y gestión de cartera para la Oficina de Extensión (IDEXUD) de la Universidad Distrital.

## Stack

- **Frontend:** React 18, Vite 5, Tailwind CSS y Recharts. En Docker lo sirve nginx.
- **Backend:** FastAPI con SQLAlchemy async, Alembic y APScheduler. Probado con Python 3.12 a 3.14; la imagen Docker usa 3.13.
- **Base de datos:** PostgreSQL 16.
- **Autenticación:** Keycloak (SSO de la Universidad) o modo demo con selector de rol.
- **Opcional:** lectura de pólizas en PDF con Claude (`ANTHROPIC_API_KEY`).

## Opción A — Todo con Docker (un solo comando)

```bash
cd idexud-backend
cp .env.example .env          # ajusta contraseñas y, si aplica, Keycloak / correo / IA
docker compose up -d --build
```

| Servicio | URL |
|---|---|
| Aplicación | http://localhost:8080 (`WEB_PORT` para cambiarlo) |
| API (Swagger) | http://localhost:8000/docs |
| pgAdmin (opcional) | `docker compose --profile herramientas up -d pgadmin` → http://localhost:5050 |

La API aplica las migraciones (`alembic upgrade head`) cada vez que arranca. Los documentos subidos quedan en el volumen `idexud_uploads_data`.

## Opción B — Desarrollo local

Necesitas Docker (para la base), Python 3.12 o superior y Node.js 20 o superior.

```bash
# 1. Base de datos
cd idexud-backend
cp .env.example .env
docker compose up -d postgres

# 2. Backend
python -m venv .venv && .venv/Scripts/activate   # en Linux/Mac: source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload                     # http://localhost:8000

# 3. Frontend (otra terminal)
cd idexud-frontend
cp .env.example .env.local
npm install
npm run dev                                       # http://localhost:5173
```

### Modos de acceso

- **Demo** (`AUTH_MODE=dev` en el backend y `VITE_KEYCLOAK_ENABLED=false` en el frontend): no hay login y un selector permite cambiar de rol (Admin, PMO, Jurídica, Financiera). El backend no arranca en este modo si `AMBIENTE=production`.
- **Institucional** (`AUTH_MODE=keycloak` y `VITE_KEYCLOAK_ENABLED=true`): login con el SSO. Los roles se toman del token según `KEYCLOAK_ROLE_MAP`.

## Pruebas y calidad

```bash
cd idexud-backend
pytest -q              # 61 pruebas; crean y usan una base aparte <base>_test
ruff check app tests
pip-audit -r requirements.txt
```

El workflow `.github/workflows/ci.yml` corre todo esto en cada push y pull request, junto con el build del frontend y `npm audit`.
