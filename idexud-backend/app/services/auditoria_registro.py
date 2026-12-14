"""Entidades cuyos cambios se registran automáticamente en la bitácora."""

from app.models.anexo import Anexo
from app.models.aseguradora import Aseguradora
from app.models.checklist import ChecklistExpedicion
from app.models.cobertura import RequisitoCobertura
from app.models.configuracion import ConfiguracionSistema
from app.models.corredor import Corredor
from app.models.documento import Documento
from app.models.poliza import Poliza
from app.models.siniestro import Siniestro

ENTIDADES_AUDITADAS = (
    Poliza, Anexo, ChecklistExpedicion, Corredor, Aseguradora,
    Siniestro, Documento, RequisitoCobertura, ConfiguracionSistema,
)
