"""
Modelo: Documento
Archivos adjuntos (PDF de la póliza, anexos, recibos de pago, soportes de
siniestro). El archivo vive en UPLOAD_DIR con un nombre UUID; aquí se guarda
su metadata y la huella SHA-256 para demostrar que no fue alterado.
"""

from datetime import datetime
from enum import Enum as PyEnum
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.poliza import Poliza


class TipoDocumento(str, PyEnum):
    POLIZA = "POLIZA"
    ANEXO = "ANEXO"
    RECIBO_PAGO = "RECIBO_PAGO"
    SOPORTE_SINIESTRO = "SOPORTE_SINIESTRO"
    OTRO = "OTRO"


class Documento(Base):
    __tablename__ = "documentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    poliza_id: Mapped[int] = mapped_column(
        ForeignKey("polizas.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tipo: Mapped[TipoDocumento] = mapped_column(
        Enum(TipoDocumento, name="tipo_documento_enum"), nullable=False
    )
    nombre_original: Mapped[str] = mapped_column(String(255), nullable=False)
    ruta: Mapped[str] = mapped_column(String(500), nullable=False, comment="Ruta relativa en UPLOAD_DIR")
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    tamano_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    descripcion: Mapped[str | None] = mapped_column(Text, nullable=True)
    subido_por: Mapped[str] = mapped_column(String(150), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    poliza: Mapped["Poliza"] = relationship("Poliza", back_populates="documentos")
