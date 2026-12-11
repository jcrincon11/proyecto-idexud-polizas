"""
Modelo: Auditoria
Bitácora inmutable de quién hizo qué, cuándo y qué cambió (antes/después).
"""

from datetime import datetime

from sqlalchemy import DateTime, Index, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Auditoria(Base):
    __tablename__ = "auditoria"
    __table_args__ = (Index("ix_auditoria_entidad", "entidad", "entidad_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    accion: Mapped[str] = mapped_column(
        String(40), nullable=False, comment="CREAR, ACTUALIZAR, ELIMINAR, SUBIR_DOCUMENTO, ..."
    )
    entidad: Mapped[str] = mapped_column(String(50), nullable=False, comment="poliza, cartera, anexo, ...")
    entidad_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    poliza_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, index=True,
        comment="Póliza relacionada (para armar la línea de tiempo)",
    )
    descripcion: Mapped[str | None] = mapped_column(String(500), nullable=True)
    cambios: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True, comment='{"campo": {"antes": x, "despues": y}}'
    )
    ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
