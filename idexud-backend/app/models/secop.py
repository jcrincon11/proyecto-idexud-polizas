"""
Modelo: ContratoSecop
Contratos de SECOP II (datos abiertos, datos.gov.co) en los que la Universidad
Distrital es el contratista. Se emparejan con los proyectos SIEXUD para
detectar diferencias de valor, fechas o prórrogas.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ContratoSecop(Base):
    __tablename__ = "contratos_secop"

    id: Mapped[int] = mapped_column(primary_key=True)
    id_contrato: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    referencia: Mapped[str | None] = mapped_column(String(300), nullable=True, index=True)
    proceso_de_compra: Mapped[str | None] = mapped_column(String(60), nullable=True)
    nombre_entidad: Mapped[str] = mapped_column(String(300), nullable=False)
    nit_entidad: Mapped[str | None] = mapped_column(String(30), nullable=True)
    departamento: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    ciudad: Mapped[str | None] = mapped_column(String(100), nullable=True)
    objeto: Mapped[str | None] = mapped_column(Text, nullable=True)
    estado: Mapped[str | None] = mapped_column(String(60), nullable=True)
    valor: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    fecha_firma: Mapped[date | None] = mapped_column(Date, nullable=True)
    fecha_inicio: Mapped[date | None] = mapped_column(Date, nullable=True)
    fecha_fin: Mapped[date | None] = mapped_column(Date, nullable=True)
    dias_adicionados: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    url: Mapped[str | None] = mapped_column(String(600), nullable=True)
    crudo: Mapped[dict] = mapped_column(JSONB, nullable=False)

    proyecto_siexud_id: Mapped[int | None] = mapped_column(
        ForeignKey("proyectos_siexud.id", ondelete="SET NULL"), nullable=True, index=True
    )
    puntaje_emparejamiento: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="0-100: confianza del emparejamiento automático"
    )
    emparejado_manual: Mapped[bool] = mapped_column(default=False, nullable=False)

    sincronizado_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
