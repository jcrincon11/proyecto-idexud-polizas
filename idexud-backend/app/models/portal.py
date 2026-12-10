"""
Modelo: EnlaceCorredor
Enlace seguro (token aleatorio, guardado como hash) para que un corredor suba
la póliza renovada sin tener cuenta en el sistema. Expira y es de un solo uso.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EnlaceCorredor(Base):
    __tablename__ = "enlaces_corredor"

    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    poliza_id: Mapped[int] = mapped_column(
        ForeignKey("polizas.id", ondelete="CASCADE"), nullable=False, index=True
    )
    corredor_id: Mapped[int | None] = mapped_column(
        ForeignKey("corredores.id", ondelete="SET NULL"), nullable=True
    )
    mensaje: Mapped[str | None] = mapped_column(Text, nullable=True)
    creado_por: Mapped[str] = mapped_column(String(150), nullable=False)
    expira_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    usado_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    documento_id: Mapped[int | None] = mapped_column(
        ForeignKey("documentos.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
