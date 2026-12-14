"""
Datos ficticios para demostraciones.

Se cargan SOLO en una base cuyo nombre termina en "_demo" (copia de la real
que arma scripts/demo_idexud.ps1). Nunca en la base de trabajo.

Todo lo ficticio queda marcado para poder distinguirlo y borrarlo:
  - pólizas:       numero_poliza empieza por "DEMO-"
  - aseguradoras:  nit empieza por "DEMO-"
  - contratistas:  numero_identificacion empieza por "DEMO-"
  - corredores:    correo en el dominio @demo.idexud.test
  - requisitos de cobertura: fuente = "DEMO"

Las fechas se calculan desde hoy, así que la demo siempre muestra pólizas
críticas, por vencer, vigentes y vencidas.

Uso (dentro del contenedor api, con la base demo):
    python -m app.demo.cargar            # borra lo ficticio anterior y carga de nuevo
    python -m app.demo.cargar --borrar   # solo borra lo ficticio
"""

import asyncio
import random
import sys
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.anexo import Anexo, TipoAnexo
from app.models.aseguradora import Aseguradora
from app.models.checklist import ChecklistExpedicion
from app.models.cobertura import RequisitoCobertura
from app.models.contratista import Contratista, TipoContratista
from app.models.corredor import Corredor
from app.models.poliza import EstadoCartera, EstadoPoliza, ModalidadGarantia, Poliza, TipoPoliza
from app.models.proyecto_siexud import ProyectoSiexud
from app.models.siniestro import EstadoSiniestro, Siniestro

PREFIJO = "DEMO-"
DOMINIO = "demo.idexud.test"

PASOS = [
    "paso1_solicitud_recibida", "paso2_docs_verificados", "paso3_borrador_revisado",
    "paso4_aprobada_juridica", "paso5_emitida_aseguradora", "paso6_radicada_idexud",
    "paso7_ingresada_sistema", "paso8_supervisor_notificado", "paso9_incluida_cartera",
    "paso10_archivada",
]

ASEGURADORAS = [
    ("Aseguradora Andina de Garantías (demo)", "DEMO-900100001"),
    ("Seguros Cordillera S.A. (demo)", "DEMO-900100002"),
    ("Confianza del Llano Seguros (demo)", "DEMO-900100003"),
]

CONTRATISTAS = [
    ("Ingeniería Sabana Verde S.A.S. (demo)", TipoContratista.PERSONA_JURIDICA, "Bogotá"),
    ("Consorcio Vías del Sumapaz (demo)", TipoContratista.CONSORCIO, "Bogotá"),
    ("Unión Temporal Educa Rural (demo)", TipoContratista.UNION_TEMPORAL, "Tunja"),
    ("Laboratorios Ambientales Tequendama (demo)", TipoContratista.PERSONA_JURIDICA, "Soacha"),
    ("Datos Abiertos Consultores S.A.S. (demo)", TipoContratista.PERSONA_JURIDICA, "Medellín"),
    ("Mariana Rojas Castillo (demo)", TipoContratista.PERSONA_NATURAL, "Bogotá"),
]

CORREDORES = [
    ("Laura Méndez", "Garantías Integrales Corredores (demo)", "lmendez"),
    ("Andrés Pineda", "Puente Seguros Asesores (demo)", "apineda"),
]

OBJETOS = [
    "Interventoría técnica a la construcción de aulas rurales",
    "Diseño e implementación de sistema de información misional",
    "Estudios de calidad del agua en la cuenca del río Bogotá",
    "Formación docente en competencias digitales",
    "Consultoría para actualización del plan de ordenamiento territorial",
    "Levantamiento topográfico y estudios de suelos",
    "Acompañamiento técnico a la estrategia de educación inicial",
    "Modernización de laboratorios de ingeniería",
]

# (días para vencer, tipo, estado de cartera, pasos de checklist hechos)
ESCENARIOS = [
    # Críticas: vencen en 7 días o menos
    (2, TipoPoliza.CUMPLIMIENTO, EstadoCartera.PENDIENTE_REINTEGRO, 6),
    (4, TipoPoliza.CALIDAD_SERVICIO, EstadoCartera.PENDIENTE_REINTEGRO, 7),
    (6, TipoPoliza.PAGO_SALARIOS, EstadoCartera.ABONADO, 8),
    # Urgentes: 8 a 15 días
    (9, TipoPoliza.CUMPLIMIENTO, EstadoCartera.PAGADO, 10),
    (12, TipoPoliza.RCE, EstadoCartera.PENDIENTE_REINTEGRO, 5),
    (14, TipoPoliza.ESTABILIDAD_OBRA, EstadoCartera.NO_APLICA, 9),
    # Próximas: 16 a 30 días
    (18, TipoPoliza.CUMPLIMIENTO, EstadoCartera.ABONADO, 8),
    (22, TipoPoliza.CORRECTO_MANEJO, EstadoCartera.PENDIENTE_REINTEGRO, 4),
    (27, TipoPoliza.CALIDAD_SERVICIO, EstadoCartera.PAGADO, 10),
    # Vigentes con holgura
    (45, TipoPoliza.CUMPLIMIENTO, EstadoCartera.PAGADO, 10),
    (75, TipoPoliza.RESPONSABILIDAD_CIVIL, EstadoCartera.PENDIENTE_REINTEGRO, 6),
    (120, TipoPoliza.CUMPLIMIENTO, EstadoCartera.ABONADO, 9),
    (150, TipoPoliza.PAGO_SALARIOS, EstadoCartera.PAGADO, 10),
    (210, TipoPoliza.CALIDAD_SERVICIO, EstadoCartera.NO_APLICA, 3),
    (300, TipoPoliza.CUMPLIMIENTO, EstadoCartera.PENDIENTE_REINTEGRO, 2),
    (365, TipoPoliza.ESTABILIDAD_OBRA, EstadoCartera.PAGADO, 10),
    # Vencidas
    (-5, TipoPoliza.CUMPLIMIENTO, EstadoCartera.PENDIENTE_REINTEGRO, 10),
    (-20, TipoPoliza.RCE, EstadoCartera.PAGADO, 10),
    (-60, TipoPoliza.CALIDAD_SERVICIO, EstadoCartera.PENDIENTE_REINTEGRO, 10),
    (-140, TipoPoliza.CUMPLIMIENTO, EstadoCartera.PAGADO, 10),
]


def verificar_base_demo(url: str) -> None:
    """Corta la ejecución si la base no es una copia de demostración."""
    nombre = url.rsplit("/", 1)[-1].split("?")[0]
    if not nombre.endswith("_demo"):
        raise SystemExit(
            f"Base '{nombre}': los datos ficticios solo se cargan en una base que termine en '_demo'."
        )


async def borrar_datos_demo(db: AsyncSession) -> None:
    """Quita todo lo ficticio. Los hijos de cada póliza se borran en cascada."""
    await db.execute(delete(Poliza).where(Poliza.numero_poliza.like(f"{PREFIJO}%")))
    await db.execute(delete(RequisitoCobertura).where(RequisitoCobertura.fuente == "DEMO"))
    await db.execute(delete(Aseguradora).where(Aseguradora.nit.like(f"{PREFIJO}%")))
    await db.execute(delete(Contratista).where(Contratista.numero_identificacion.like(f"{PREFIJO}%")))
    await db.execute(delete(Corredor).where(Corredor.email_principal.like(f"%@{DOMINIO}")))
    await db.flush()


def _checklist(poliza_id: int, hechos: int) -> ChecklistExpedicion:
    c = ChecklistExpedicion(poliza_id=poliza_id)
    for paso in PASOS[:hechos]:
        setattr(c, paso, True)
    return c


async def _proyectos_para_vincular(db: AsyncSession, cuantos: int) -> list[ProyectoSiexud]:
    """Proyectos reales en ejecución con valor y fecha de fin (para el semáforo)."""
    return list((await db.execute(
        select(ProyectoSiexud)
        .where(ProyectoSiexud.estado == "EN EJECUCIÓN",
               ProyectoSiexud.valor_vigente > 0,
               ProyectoSiexud.fecha_fin_vigente.isnot(None))
        .order_by(ProyectoSiexud.valor_vigente.desc())
        .limit(cuantos)
    )).scalars().all())


async def cargar_datos_demo(db: AsyncSession, hoy: date | None = None) -> dict:
    hoy = hoy or date.today()
    azar = random.Random(2026)  # mismo resultado en cada carga
    await borrar_datos_demo(db)

    aseguradoras = [Aseguradora(nombre=n, nit=nit, contacto_email=f"polizas{i}@{DOMINIO}",
                                contacto_telefono=f"601 555 01{i:02d}", activa=True)
                    for i, (n, nit) in enumerate(ASEGURADORAS, 1)]
    contratistas = [Contratista(nombre_razon_social=n, tipo=t, ciudad=ciudad,
                                numero_identificacion=f"{PREFIJO}{800200000 + i}",
                                email=f"contratista{i}@{DOMINIO}", telefono=f"300 555 02{i:02d}")
                    for i, (n, t, ciudad) in enumerate(CONTRATISTAS, 1)]
    corredores = [Corredor(nombre_corredor=nombre, empresa=empresa, activo=True,
                           email_principal=f"{usuario}@{DOMINIO}", telefono_principal=f"310 555 03{i:02d}")
                  for i, (nombre, empresa, usuario) in enumerate(CORREDORES, 1)]
    db.add_all(aseguradoras + contratistas + corredores)
    await db.flush()

    proyectos = await _proyectos_para_vincular(db, 4)
    polizas: list[Poliza] = []

    for n, (dias, tipo, cartera, pasos) in enumerate(ESCENARIOS, 1):
        valor_contrato = Decimal(azar.choice([180, 250, 420, 600, 850, 1200, 2400])) * 1_000_000
        porcentaje = Decimal(azar.choice([10, 10, 20, 30]))
        valor_asegurado = (valor_contrato * porcentaje / 100).quantize(Decimal("1"))
        prima = (valor_asegurado * Decimal(azar.choice(["0.008", "0.012", "0.018"]))).quantize(Decimal("1"))
        hasta = hoy + timedelta(days=dias)
        desde = hasta - timedelta(days=azar.choice([180, 270, 365, 540]))
        estado = EstadoPoliza.VENCIDA if dias < 0 else (EstadoPoliza.POR_VENCER if dias <= 30 else EstadoPoliza.ACTIVA)

        p = Poliza(
            numero_poliza=f"{PREFIJO}{tipo.value[:3]}-{2026}{n:04d}",
            tipo=tipo, modalidad=ModalidadGarantia.POLIZA_SEGURO, estado=estado,
            vigencia_desde=desde, vigencia_hasta=hasta,
            valor_asegurado=valor_asegurado, valor_prima=prima, porcentaje_cobertura=porcentaje,
            valor_contrato=valor_contrato,
            numero_contrato=f"CI-{100 + n}-{desde.year}",
            objeto_contrato=azar.choice(OBJETOS),
            aseguradora_id=azar.choice(aseguradoras).id,
            contratista_id=azar.choice(contratistas).id,
            corredor_id=azar.choice(corredores).id if n % 4 else None,
            fecha_radicacion=desde + timedelta(days=3),
            fecha_aprobacion=desde + timedelta(days=8) if pasos >= 4 else None,
            aprobado_por="juridica.demo@udistrital.edu.co" if pasos >= 4 else None,
            requiere_acta_inicio=False, alertas_enviadas=0,
            centro_costo_solicitante=f"CC-{azar.randint(100, 199)}",
            centro_costo_pagador=f"CC-{azar.randint(200, 299)}",
            estado_cartera=cartera,
            notas_internas="[DEMO] Registro ficticio para demostración.",
            modificado_por="demo",
        )
        if cartera in (EstadoCartera.PENDIENTE_REINTEGRO, EstadoCartera.ABONADO, EstadoCartera.PAGADO):
            p.orden_pago_numero = f"OP-DEMO-{3000 + n}"
            # Antigüedades variadas para el gráfico de cartera (0-30 ... +90 días)
            p.orden_pago_fecha = hoy - timedelta(days=azar.choice([12, 25, 48, 75, 110, 160]))
        if cartera == EstadoCartera.PAGADO:
            p.enlace_soporte_pago = "https://nextcloud.ejemplo.test/s/soporte-demo"
        db.add(p)
        polizas.append(p)
    await db.flush()
    db.add_all(_checklist(p.id, esc[3]) for p, esc in zip(polizas, ESCENARIOS))

    # Vínculo con proyectos SIEXUD reales para el semáforo de cobertura:
    #  - proyecto 1: CUMPLIMIENTO suficiente y con vigencia → VERDE
    #  - proyecto 2: CUMPLIMIENTO por debajo del valor exigido → AMARILLO
    #  - proyecto 3: exige además CALIDAD_SERVICIO y no la tiene → ROJO
    for i, proyecto in enumerate(proyectos[:3]):
        fin = proyecto.fecha_fin_vigente
        valor = Decimal(proyecto.valor_vigente)
        p = Poliza(
            numero_poliza=f"{PREFIJO}COB-{i + 1:03d}", tipo=TipoPoliza.CUMPLIMIENTO,
            modalidad=ModalidadGarantia.POLIZA_SEGURO, estado=EstadoPoliza.ACTIVA,
            vigencia_desde=hoy - timedelta(days=90),
            vigencia_hasta=max(fin, hoy) + timedelta(days=200),
            valor_asegurado=(valor * Decimal("0.10" if i != 1 else "0.04")).quantize(Decimal("1")),
            valor_prima=(valor * Decimal("0.001")).quantize(Decimal("1")),
            porcentaje_cobertura=Decimal("10"), valor_contrato=valor,
            numero_contrato=proyecto.numero_externo, objeto_contrato=(proyecto.objeto or proyecto.nombre)[:500],
            aseguradora_id=aseguradoras[i].id, contratista_id=contratistas[i].id,
            corredor_id=corredores[i % 2].id, proyecto_siexud_id=proyecto.id,
            requiere_acta_inicio=False, alertas_enviadas=0,
            estado_cartera=EstadoCartera.NO_APLICA,
            notas_internas="[DEMO] Póliza ficticia vinculada a un proyecto SIEXUD real.",
            modificado_por="demo",
        )
        db.add(p)
        await db.flush()
        db.add(_checklist(p.id, 10))
        if i == 2:
            db.add_all([
                RequisitoCobertura(proyecto_siexud_id=proyecto.id, tipo=TipoPoliza.CUMPLIMIENTO,
                                   porcentaje_valor=Decimal("10"), meses_posteriores=6, fuente="DEMO"),
                RequisitoCobertura(proyecto_siexud_id=proyecto.id, tipo=TipoPoliza.CALIDAD_SERVICIO,
                                   porcentaje_valor=Decimal("20"), meses_posteriores=12, fuente="DEMO"),
            ])
        polizas.append(p)
    await db.flush()

    # Renovación: la vencida hace 140 días fue reemplazada por la de 365 días
    anterior, nueva = polizas[19], polizas[15]
    anterior.estado = EstadoPoliza.RENOVADA
    nueva.poliza_anterior_id = anterior.id

    # Siniestros en distintos estados
    reclamos = [
        (polizas[0], EstadoSiniestro.EN_INVESTIGACION, "Incumplimiento parcial del cronograma de entregas.", 45, None),
        (polizas[4], EstadoSiniestro.REPORTADO, "Daño a vehículo de tercero durante visita de obra.", 12, None),
        (polizas[17], EstadoSiniestro.PAGADO, "Lesión de un tercero en el área de trabajo.", 30, Decimal("0.6")),
        (polizas[18], EstadoSiniestro.NEGADO, "Fallas en el servicio reportadas por la entidad.", 20, None),
    ]
    for i, (p, estado, descripcion, pct, reconocido) in enumerate(reclamos, 1):
        ocurrio = min(p.vigencia_hasta, hoy) - timedelta(days=40)
        reclamado = (p.valor_asegurado * Decimal(pct) / 100).quantize(Decimal("1"))
        db.add(Siniestro(
            poliza_id=p.id, numero_radicado=f"SIN-DEMO-{i:03d}", estado=estado,
            fecha_ocurrencia=ocurrio, fecha_reporte=ocurrio + timedelta(days=5),
            descripcion=descripcion, valor_reclamado=reclamado,
            valor_reconocido=(reclamado * reconocido).quantize(Decimal("1")) if reconocido else None,
            fecha_resolucion=ocurrio + timedelta(days=35) if estado in (EstadoSiniestro.PAGADO, EstadoSiniestro.NEGADO) else None,
        ))

    # Anexos de prórroga y adición
    db.add_all([
        Anexo(poliza_id=polizas[9].id, tipo=TipoAnexo.PRORROGA, fecha_inicio=hoy - timedelta(days=30),
              nueva_fecha_fin=polizas[9].vigencia_hasta, observaciones="[DEMO] Prórroga de 3 meses."),
        Anexo(poliza_id=polizas[11].id, tipo=TipoAnexo.AMBAS, fecha_inicio=hoy - timedelta(days=15),
              nueva_fecha_fin=polizas[11].vigencia_hasta, valor_adicionado=Decimal("120000000"),
              observaciones="[DEMO] Prórroga y adición de $120 millones."),
    ])
    await db.flush()
    return {"polizas": len(polizas), "proyectos_vinculados": len(proyectos[:3]),
            "siniestros": len(reclamos), "anexos": 2}


async def _main(argv: list[str]) -> None:
    from app.core.config import settings
    from app.db.session import AsyncSessionLocal
    from app.services.alertas_service import ejecutar_ciclo

    verificar_base_demo(settings.DATABASE_URL)
    async with AsyncSessionLocal() as db:
        if "--borrar" in argv:
            await borrar_datos_demo(db)
            await db.commit()
            print("Datos ficticios borrados.")
            return
        resumen = await cargar_datos_demo(db)
        await db.commit()
        print("Datos ficticios cargados:", resumen)
        # Genera las alertas de la demo (en modo demo no se envían correos).
        print("Ciclo de alertas:", (await ejecutar_ciclo(db)).como_dict())


if __name__ == "__main__":
    asyncio.run(_main(sys.argv[1:]))
