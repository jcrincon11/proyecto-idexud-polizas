"""
Modelo: RequisitoCobertura
Amparos que exige un contrato (proyecto SIEXUD): tipo de póliza, porcentaje
del valor del contrato y cuánto tiempo después del fin del contrato debe
seguir vigente. Si un proyecto no tiene requisitos propios se usan los
requisitos por defecto definidos en Configuración.
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.poliza import TipoPoliza


class RequisitoCobertura(Base):
    __tablename__ = "requisitos_cobertura"
    __table_args__ = (UniqueConstraint("proyecto_siexud_id", "tipo", name="uq_requisito_proyecto_tipo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    proyecto_siexud_id: Mapped[int] = mapped_column(
        ForeignKey("proyectos_siexud.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tipo: Mapped[TipoPoliza] = mapped_column(
        Enum(TipoPoliza, name="tipo_poliza_enum", create_type=False), nullable=False
    )
    porcentaje_valor: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, comment="% del valor vigente del contrato"
    )
    meses_posteriores: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0,
        comment="Meses que la póliza debe cubrir después del fin del contrato",
    )
    fuente: Mapped[str | None] = mapped_column(String(200), nullable=True, comment="Cláusula / documento")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
