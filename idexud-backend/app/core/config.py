from typing import List, Optional

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        case_sensitive=True, env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    PROJECT_NAME: str = "IDEXUD Pólizas"
    PROJECT_VERSION: str = "2.0.0"
    API_V1_PREFIX: str = "/api/v1"
    AMBIENTE: str = "development"          # development | staging | production
    LOG_LEVEL: str = "INFO"                # DEBUG activa también el SQL de SQLAlchemy
    FRONTEND_URL: str = "http://localhost:5173"

    # ── Base de datos ────────────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/idexud_polizas"
    POSTGRES_USER: Optional[str] = None
    POSTGRES_PASSWORD: Optional[str] = None
    POSTGRES_DB: Optional[str] = None

    # ── Autenticación ────────────────────────────────────────────────────────
    # AUTH_MODE:
    #   keycloak → exige un Bearer JWT válido emitido por Keycloak.
    #   dev      → además acepta peticiones sin token como un usuario de
    #              desarrollo (rol tomado del header X-Dev-Rol). Nunca en producción.
    AUTH_MODE: str = "dev"
    KEYCLOAK_URL: str = ""                 # ej. https://sso.udistrital.edu.co
    KEYCLOAK_REALM: str = ""
    KEYCLOAK_CLIENT_ID: str = ""           # audiencia esperada / cliente del frontend
    # Mapeo de roles de Keycloak → roles del sistema (separados por coma: kc=sistema)
    KEYCLOAK_ROLE_MAP: str = (
        "idexud-admin=ADMIN,idexud-pmo=PMO,idexud-juridica=JURIDICA,idexud-financiera=FINANCIERA"
    )

    # API key solo para integraciones máquina a máquina (no para el navegador).
    API_KEY: str = ""

    # Firma de enlaces públicos (portal de corredores)
    SECRET_KEY: str = "CAMBIAR-EN-PRODUCCION"

    # ── CORS ─────────────────────────────────────────────────────────────────
    CORS_ORIGINS: List[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # ── Correo (alertas) ─────────────────────────────────────────────────────
    MAIL_ENABLED: bool = False             # False → se registra la alerta sin enviar
    MAIL_SERVER: str = ""
    MAIL_PORT: int = 587
    MAIL_USERNAME: str = ""
    MAIL_PASSWORD: str = ""
    MAIL_FROM: str = "notificaciones@idexud.edu.co"
    MAIL_STARTTLS: bool = True
    MAIL_SSL_TLS: bool = False
    MAIL_DESTINATARIOS_ADMIN: str = ""     # correos separados por coma (copia de todo)

    # ── Scheduler ────────────────────────────────────────────────────────────
    SCHEDULER_ENABLED: bool = True
    ALERT_DAYS_BEFORE_EXPIRY: str = "90,30,15,7,3,1"
    TIMEZONE: str = "America/Bogota"

    # ── Documentos ───────────────────────────────────────────────────────────
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE_MB: int = 10

    # ── Inteligencia artificial ──────────────────────────────────────────────
    # Proveedores en orden de preferencia; si uno falla (sin clave, sin
    # internet, límite diario) se intenta el siguiente.
    IA_PROVEEDORES: str = "gemini,ollama"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    # Ollama corre en el PC; desde Docker se llega por host.docker.internal
    OLLAMA_URL: str = "http://host.docker.internal:11434"
    OLLAMA_MODEL: str = "qwen2.5-coder:3b"
    ANTHROPIC_API_KEY: str = ""
    CLAUDE_MODEL: str = "claude-opus-5-5"

    @property
    def ia_proveedores(self) -> list[str]:
        return [x.strip().lower() for x in self.IA_PROVEEDORES.split(",") if x.strip()]

    # ── Integraciones externas ───────────────────────────────────────────────
    SECOP_DATASET_URL: str = "https://www.datos.gov.co/resource/jbjy-vk9h.json"
    NIT_UNIVERSIDAD: str = "899999230"

    # ── Reportes ─────────────────────────────────────────────────────────────
    EXCEL_PROTECTION_PASSWORD: str = ""    # vacío → se genera una aleatoria por archivo

    # ── Datos de demostración ────────────────────────────────────────────────
    ENABLE_SEED: bool = False
    # Modo demo: la API apunta a una COPIA de la base con datos ficticios
    # (scripts/demo_idexud.ps1). La interfaz muestra un aviso y nunca se
    # envían correos, aunque MAIL_ENABLED esté activo en el .env.
    MODO_DEMO: bool = False

    @model_validator(mode="after")
    def _demo_sin_correos(self) -> "Settings":
        if self.MODO_DEMO:
            self.MAIL_ENABLED = False
        return self

    @property
    def is_development(self) -> bool:
        return self.AMBIENTE == "development"

    @property
    def is_production(self) -> bool:
        return self.AMBIENTE == "production"

    @property
    def DATABASE_URL_SYNC(self) -> str:
        """URL síncrona (psycopg2) requerida por Alembic — elimina el driver async."""
        return self.DATABASE_URL.replace("+asyncpg", "").replace("+aiopg", "")

    @property
    def alert_days(self) -> list[int]:
        return sorted({int(d) for d in self.ALERT_DAYS_BEFORE_EXPIRY.split(",") if d.strip()}, reverse=True)

    @property
    def keycloak_role_map(self) -> dict[str, str]:
        pares = (p.split("=", 1) for p in self.KEYCLOAK_ROLE_MAP.split(",") if "=" in p)
        return {k.strip(): v.strip() for k, v in pares}

    @property
    def keycloak_issuer(self) -> str:
        return f"{self.KEYCLOAK_URL.rstrip('/')}/realms/{self.KEYCLOAK_REALM}"


settings = Settings()

if settings.is_production and settings.AUTH_MODE != "keycloak":
    raise RuntimeError("En producción AUTH_MODE debe ser 'keycloak'.")
