"""
app/schemas/anexo.py
Schemas Pydantic v2 para el recurso Anexo (prórrogas / adiciones de una póliza).
"""
from datetime import date, datetime

from pydantic import Field, model_validator

from app.models.anexo import TipoAnexo
from app.schemas.base import CopAmount, SchemaBase


class AnexoBase(SchemaBase):
    tipo: TipoAnexo
    fecha_inicio: date
    nueva_fecha_fin: date | None = None
    valor_adicionado: CopAmount | None = None
    observaciones: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _validar_fechas(self) -> "AnexoBase":
        if self.nueva_fecha_fin is not None and self.nueva_fecha_fin < self.fecha_inicio:
            raise ValueError("La nueva fecha de fin no puede ser anterior a la fecha de inicio.")
        return self


class AnexoCreate(AnexoBase):
    pass


class AnexoResponse(AnexoBase):
    id: int
    poliza_id: int
    created_at: datetime
    updated_at: datetime
