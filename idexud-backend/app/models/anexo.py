"""
Modelo: Anexo
Registra las modificaciones posteriores a la expedición de una póliza:
prórrogas de vigencia, adiciones de valor asegurado, o ambas a la vez.
"""

from datetime import date, datetime
from decimal import Decimal
from enum import Enum as PyEnum
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Numeric, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.poliza import Poliza


class TipoAnexo(str, PyEnum):
    """
    Los valores coinciden exactamente con las opciones que envía el
    formulario del frontend (AnexosModal), así el schema no necesita
    traducir entre el texto mostrado al usuario y el valor persistido.
    """
    PRORROGA = "Prórroga"
    ADICION_DINERO = "Adición de dinero"
    AMBAS = "Ambas"


class Anexo(Base):
    __tablename__ = "anexos"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    poliza_id: Mapped[int] = mapped_column(
        ForeignKey("polizas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    tipo: Mapped[TipoAnexo] = mapped_column(
        Enum(
            TipoAnexo,
            name="tipo_anexo_enum",
            # Por defecto SQLAlchemy persiste el .name del enum (p.ej. "PRORROGA").
            # Usamos .value para que la columna guarde el mismo texto que
            # muestra/envía el frontend ("Prórroga", "Adición de dinero", "Ambas").
            values_callable=lambda enum_cls: [e.value for e in enum_cls],
        ),
        nullable=False,
        comment="Prórroga, Adición de dinero, o Ambas",
    )
    fecha_inicio: Mapped[date] = mapped_column(
        Date, nullable=False,
        comment="Fecha desde la que rige el anexo"
    )
    nueva_fecha_fin: Mapped[date | None] = mapped_column(
        Date, nullable=True,
        comment="Nueva fecha de vencimiento de la póliza (si el anexo prorroga la vigencia)"
    )
    valor_adicionado: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=20, scale=2), nullable=True,
        comment="Valor adicionado al valor asegurado en COP (si el anexo adiciona dinero)"
    )
    observaciones: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Auditoría
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Relaciones
    poliza: Mapped["Poliza"] = relationship("Poliza", back_populates="anexos")

    def __repr__(self) -> str:
        return (
            f"<Anexo(id={self.id}, poliza_id={self.poliza_id}, "
            f"tipo={self.tipo}, fecha_inicio={self.fecha_inicio})>"
        )
