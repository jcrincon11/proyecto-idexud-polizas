"""esquema base: tablas creadas originalmente con create_all

Esta migración no existía: las tablas originales (aseguradoras, contratistas,
usuarios, polizas, alertas_vencimiento, checklist_expedicion, siniestros) se
creaban con Base.metadata.create_all() y luego se hacía "alembic stamp head".
Con ella, "alembic upgrade head" puede construir la base de datos desde cero.

En bases que ya están en head no tiene ningún efecto.

Revision ID: 0a1b2c3d4e5f
Revises:
Create Date: 2026-12-09
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0a1b2c3d4e5f"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('aseguradoras',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('nombre', sa.String(length=200), nullable=False),
    sa.Column('nit', sa.String(length=20), nullable=False),
    sa.Column('contacto_nombre', sa.String(length=150), nullable=True),
    sa.Column('contacto_email', sa.String(length=254), nullable=True),
    sa.Column('contacto_telefono', sa.String(length=20), nullable=True),
    sa.Column('direccion', sa.Text(), nullable=True),
    sa.Column('activa', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('nit')
    )
    op.create_index(op.f('ix_aseguradoras_id'), 'aseguradoras', ['id'], unique=False)
    op.create_index(op.f('ix_aseguradoras_nombre'), 'aseguradoras', ['nombre'], unique=True)
    op.create_table('contratistas',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tipo', sa.Enum('PERSONA_NATURAL', 'PERSONA_JURIDICA', 'CONSORCIO', 'UNION_TEMPORAL', name='tipo_contratista_enum'), nullable=False),
    sa.Column('nombre_razon_social', sa.String(length=300), nullable=False),
    sa.Column('numero_identificacion', sa.String(length=30), nullable=False, comment='NIT o Cédula de ciudadanía según tipo_contratista'),
    sa.Column('digito_verificacion', sa.String(length=1), nullable=True, comment='Dígito de verificación del NIT (solo para personas jurídicas)'),
    sa.Column('email', sa.String(length=254), nullable=True),
    sa.Column('telefono', sa.String(length=20), nullable=True),
    sa.Column('direccion', sa.Text(), nullable=True),
    sa.Column('ciudad', sa.String(length=100), nullable=True),
    sa.Column('rep_legal_nombre', sa.String(length=150), nullable=True),
    sa.Column('rep_legal_cedula', sa.String(length=20), nullable=True),
    sa.Column('rep_legal_email', sa.String(length=254), nullable=True),
    sa.Column('activo', sa.Boolean(), nullable=False),
    sa.Column('notas', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_contratistas_id'), 'contratistas', ['id'], unique=False)
    op.create_index(op.f('ix_contratistas_nombre_razon_social'), 'contratistas', ['nombre_razon_social'], unique=False)
    op.create_index(op.f('ix_contratistas_numero_identificacion'), 'contratistas', ['numero_identificacion'], unique=True)
    op.create_table('usuarios',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('email', sa.String(length=254), nullable=False),
    sa.Column('nombre_completo', sa.String(length=200), nullable=False),
    sa.Column('hashed_password', sa.String(length=255), nullable=False),
    sa.Column('rol', sa.Enum('ADMIN', 'JURIDICO', 'OPERATIVO', 'SOLO_LECTURA', name='rol_usuario_enum'), nullable=False),
    sa.Column('activo', sa.Boolean(), nullable=False),
    sa.Column('ultimo_login', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_usuarios_email'), 'usuarios', ['email'], unique=True)
    op.create_index(op.f('ix_usuarios_id'), 'usuarios', ['id'], unique=False)
    op.create_table('polizas',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('numero_poliza', sa.String(length=100), nullable=False, comment='Número de póliza emitido por la aseguradora'),
    sa.Column('tipo', sa.Enum('CUMPLIMIENTO', 'RCE', 'CALIDAD_SERVICIO', 'PAGO_SALARIOS', 'ESTABILIDAD_OBRA', 'CORRECTO_MANEJO', 'RESPONSABILIDAD_CIVIL', 'OTRO', name='tipo_poliza_enum'), nullable=False),
    sa.Column('modalidad', sa.Enum('POLIZA_SEGURO', 'PAGARE', 'FIDUCIA', 'GARANTIA_BANCARIA', 'OTRO', name='modalidad_garantia_enum'), nullable=False),
    sa.Column('estado', sa.Enum('BORRADOR', 'PENDIENTE_REVISION', 'ACTIVA', 'POR_VENCER', 'VENCIDA', 'RENOVADA', 'ANULADA', name='estado_poliza_enum'), nullable=False),
    sa.Column('vigencia_desde', sa.Date(), nullable=False),
    sa.Column('vigencia_hasta', sa.Date(), nullable=False),
    sa.Column('valor_asegurado', sa.Numeric(precision=20, scale=2), nullable=False, comment='Valor cubierto en COP'),
    sa.Column('valor_prima', sa.Numeric(precision=20, scale=2), nullable=True, comment='Prima pagada por el contratista en COP'),
    sa.Column('porcentaje_cobertura', sa.Numeric(precision=5, scale=2), nullable=True, comment='Porcentaje del valor del contrato cubierto (ej. 10.00 para 10%)'),
    sa.Column('numero_contrato', sa.String(length=100), nullable=True, comment='Número del contrato asociado en la UD / Idexud'),
    sa.Column('objeto_contrato', sa.Text(), nullable=True, comment='Objeto del contrato al que está vinculada la póliza'),
    sa.Column('valor_contrato', sa.Numeric(precision=20, scale=2), nullable=True, comment='Valor total del contrato en COP'),
    sa.Column('numero_adicion', sa.String(length=50), nullable=True, comment='Número de adición o modificación contractual si aplica'),
    sa.Column('aseguradora_id', sa.Integer(), nullable=False),
    sa.Column('contratista_id', sa.Integer(), nullable=False),
    sa.Column('poliza_anterior_id', sa.Integer(), nullable=True, comment='ID de la póliza a la que ésta renueva/reemplaza'),
    sa.Column('ruta_documento', sa.String(length=500), nullable=True, comment='Ruta relativa al PDF de la póliza almacenado en el servidor'),
    sa.Column('fecha_radicacion', sa.Date(), nullable=True, comment='Fecha en que el contratista radicó la póliza ante Idexud'),
    sa.Column('fecha_aprobacion', sa.Date(), nullable=True, comment='Fecha en que el área jurídica aprobó la póliza'),
    sa.Column('aprobado_por', sa.String(length=150), nullable=True, comment='Nombre del funcionario que aprobó la póliza'),
    sa.Column('requiere_acta_inicio', sa.Boolean(), nullable=False, comment='True si la póliza cubre desde el acta de inicio del contrato'),
    sa.Column('alertas_enviadas', sa.Integer(), nullable=False, comment='Contador de alertas de vencimiento enviadas'),
    sa.Column('notas_internas', sa.Text(), nullable=True, comment='Observaciones internas del área jurídica / Idexud'),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['aseguradora_id'], ['aseguradoras.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['contratista_id'], ['contratistas.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['poliza_anterior_id'], ['polizas.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_polizas_aseguradora_id'), 'polizas', ['aseguradora_id'], unique=False)
    op.create_index(op.f('ix_polizas_contratista_id'), 'polizas', ['contratista_id'], unique=False)
    op.create_index(op.f('ix_polizas_estado'), 'polizas', ['estado'], unique=False)
    op.create_index(op.f('ix_polizas_id'), 'polizas', ['id'], unique=False)
    op.create_index(op.f('ix_polizas_numero_contrato'), 'polizas', ['numero_contrato'], unique=False)
    op.create_index(op.f('ix_polizas_numero_poliza'), 'polizas', ['numero_poliza'], unique=True)
    op.create_index(op.f('ix_polizas_tipo'), 'polizas', ['tipo'], unique=False)
    op.create_index(op.f('ix_polizas_vigencia_desde'), 'polizas', ['vigencia_desde'], unique=False)
    op.create_index(op.f('ix_polizas_vigencia_hasta'), 'polizas', ['vigencia_hasta'], unique=False)
    op.create_table('alertas_vencimiento',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('poliza_id', sa.Integer(), nullable=False),
    sa.Column('dias_restantes', sa.Integer(), nullable=False, comment='Días que faltaban para el vencimiento al crear la alerta'),
    sa.Column('canal', sa.Enum('EMAIL', 'SISTEMA', 'WHATSAPP', 'SMS', name='canal_alerta_enum'), nullable=False),
    sa.Column('destinatario', sa.String(length=254), nullable=False, comment='Email o identificador del destinatario'),
    sa.Column('estado', sa.Enum('PENDIENTE', 'ENVIADA', 'FALLIDA', 'IGNORADA', name='estado_alerta_enum'), nullable=False),
    sa.Column('mensaje_error', sa.Text(), nullable=True, comment='Descripción del error si el estado es FALLIDA'),
    sa.Column('leida', sa.Boolean(), nullable=False),
    sa.Column('programada_para', sa.DateTime(timezone=True), nullable=False, comment='Momento en que se programó el envío'),
    sa.Column('enviada_at', sa.DateTime(timezone=True), nullable=True, comment='Momento real en que se despachó el mensaje'),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['poliza_id'], ['polizas.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_alertas_vencimiento_estado'), 'alertas_vencimiento', ['estado'], unique=False)
    op.create_index(op.f('ix_alertas_vencimiento_id'), 'alertas_vencimiento', ['id'], unique=False)
    op.create_index(op.f('ix_alertas_vencimiento_poliza_id'), 'alertas_vencimiento', ['poliza_id'], unique=False)
    op.create_table('checklist_expedicion',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('poliza_id', sa.Integer(), nullable=False),
    sa.Column('paso1_solicitud_recibida', sa.Boolean(), nullable=False),
    sa.Column('paso1_fecha', sa.DateTime(timezone=True), nullable=True),
    sa.Column('paso1_responsable', sa.String(length=150), nullable=True),
    sa.Column('paso2_docs_verificados', sa.Boolean(), nullable=False),
    sa.Column('paso2_fecha', sa.DateTime(timezone=True), nullable=True),
    sa.Column('paso2_responsable', sa.String(length=150), nullable=True),
    sa.Column('paso2_observacion', sa.Text(), nullable=True, comment='Documentos faltantes o con observación'),
    sa.Column('paso3_borrador_revisado', sa.Boolean(), nullable=False),
    sa.Column('paso3_fecha', sa.DateTime(timezone=True), nullable=True),
    sa.Column('paso3_responsable', sa.String(length=150), nullable=True),
    sa.Column('paso4_aprobada_juridica', sa.Boolean(), nullable=False),
    sa.Column('paso4_fecha', sa.DateTime(timezone=True), nullable=True),
    sa.Column('paso4_responsable', sa.String(length=150), nullable=True),
    sa.Column('paso5_emitida_aseguradora', sa.Boolean(), nullable=False),
    sa.Column('paso5_fecha', sa.DateTime(timezone=True), nullable=True),
    sa.Column('paso6_radicada_idexud', sa.Boolean(), nullable=False),
    sa.Column('paso6_fecha', sa.DateTime(timezone=True), nullable=True),
    sa.Column('paso6_numero_radicado', sa.String(length=50), nullable=True),
    sa.Column('paso7_ingresada_sistema', sa.Boolean(), nullable=False),
    sa.Column('paso7_fecha', sa.DateTime(timezone=True), nullable=True),
    sa.Column('paso7_responsable', sa.String(length=150), nullable=True),
    sa.Column('paso8_supervisor_notificado', sa.Boolean(), nullable=False),
    sa.Column('paso8_fecha', sa.DateTime(timezone=True), nullable=True),
    sa.Column('paso8_email_destino', sa.String(length=254), nullable=True),
    sa.Column('paso9_incluida_cartera', sa.Boolean(), nullable=False),
    sa.Column('paso9_fecha', sa.DateTime(timezone=True), nullable=True),
    sa.Column('paso10_archivada', sa.Boolean(), nullable=False),
    sa.Column('paso10_fecha', sa.DateTime(timezone=True), nullable=True),
    sa.Column('paso10_ubicacion_fisico', sa.String(length=200), nullable=True, comment='Ej: Carpeta 42 - Archivador 3 - Bodega Norte'),
    sa.Column('notas', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['poliza_id'], ['polizas.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_checklist_expedicion_id'), 'checklist_expedicion', ['id'], unique=False)
    op.create_index(op.f('ix_checklist_expedicion_poliza_id'), 'checklist_expedicion', ['poliza_id'], unique=True)
    op.create_table('siniestros',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('poliza_id', sa.Integer(), nullable=False),
    sa.Column('numero_radicado', sa.String(length=100), nullable=True, comment='Número de radicación ante la aseguradora'),
    sa.Column('fecha_ocurrencia', sa.Date(), nullable=False),
    sa.Column('fecha_reporte', sa.Date(), nullable=False),
    sa.Column('descripcion', sa.Text(), nullable=False),
    sa.Column('valor_reclamado', sa.Numeric(precision=20, scale=2), nullable=True, comment='Valor reclamado a la aseguradora en COP'),
    sa.Column('valor_reconocido', sa.Numeric(precision=20, scale=2), nullable=True, comment='Valor efectivamente pagado/reconocido por la aseguradora en COP'),
    sa.Column('estado', sa.Enum('REPORTADO', 'EN_INVESTIGACION', 'APROBADO', 'PAGADO', 'NEGADO', 'CERRADO', name='estado_siniestro_enum'), nullable=False),
    sa.Column('fecha_resolucion', sa.Date(), nullable=True),
    sa.Column('observaciones', sa.Text(), nullable=True),
    sa.Column('ruta_documento_soporte', sa.String(length=500), nullable=True, comment='Ruta al documento de soporte del siniestro'),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['poliza_id'], ['polizas.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('numero_radicado')
    )
    op.create_index(op.f('ix_siniestros_estado'), 'siniestros', ['estado'], unique=False)
    op.create_index(op.f('ix_siniestros_id'), 'siniestros', ['id'], unique=False)
    op.create_index(op.f('ix_siniestros_poliza_id'), 'siniestros', ['poliza_id'], unique=False)


def downgrade() -> None:
    for tabla in ("siniestros", "checklist_expedicion", "alertas_vencimiento",
                  "polizas", "usuarios", "contratistas", "aseguradoras"):
        op.drop_table(tabla)
    for enum in ("estado_siniestro_enum", "canal_alerta_enum", "estado_alerta_enum",
                 "estado_poliza_enum", "modalidad_garantia_enum", "tipo_poliza_enum",
                 "rol_usuario_enum", "tipo_contratista_enum"):
        op.execute(f"DROP TYPE IF EXISTS {enum}")
