"""
Modelo: ConfiguracionSistema
Parámetros editables desde la pantalla de Configuración (clave → valor JSON).
Los valores por defecto viven en app/services/configuracion_service.py.
"""

from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ConfiguracionSistema(Base):
    __tablename__ = "configuracion_sistema"

    clave: Mapped[str] = mapped_column(String(80), primary_key=True)
    valor: Mapped[dict | list | str | int | float | bool] = mapped_column(JSONB, nullable=False)
    modificado_por: Mapped[str | None] = mapped_column(String(150), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
