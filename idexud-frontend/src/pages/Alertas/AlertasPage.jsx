/**
 * Motor de alertas (N-01 / E-01 / E-02 / E-03).
 *
 * - Bandeja de alertas generadas por el scheduler: internas (campanita) y correos.
 * - Estado del programador de tareas con la próxima ejecución de cada tarea.
 * - ADMIN puede ejecutar una tarea en el momento (útil en la demo).
 */
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import {
  Bell, Mail, Play, RefreshCw, CheckCheck, EyeOff, Clock, AlertTriangle, CheckCircle2, XCircle,
} from 'lucide-react';
import DashboardHeader from '../../components/layout/DashboardHeader';
import Pagination from '../../components/ui/Pagination';
import { Cargando, ErrorCaja, Vacio, BotonCarga } from '../../components/ui/Estados';
import { alertasApi, schedulerApi } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { fechaHora, haceCuanto } from '../../utils/formato';

const TAREAS = {
  alertas: { nombre: 'Estados y alertas de vencimiento', detalle: 'Marca VENCIDA / POR VENCER y avisa a 90, 30, 15, 7, 3 y 1 día.' },
  resumen_semanal: { nombre: 'Resumen semanal', detalle: 'Lunes: lo que vence en la semana, por correo.' },
  informe_mensual: { nombre: 'Informe mensual', detalle: 'Día 1: informe ejecutivo en PDF por correo a dirección.' },
  siexud: { nombre: 'Sincronización SIEXUD', detalle: 'Trae los proyectos actualizados de la API OFEX.' },
  secop: { nombre: 'Cruce con SECOP II', detalle: 'Descarga contratos de la UD en datos.gov.co y busca diferencias.' },
};

const TIPOS = {
  VENCIMIENTO: { label: 'Por vencer', clase: 'bg-amber-50 text-amber-700' },
  VENCIDA: { label: 'Vencida', clase: 'bg-red-50 text-red-700' },
  CARTERA: { label: 'Cartera', clase: 'bg-blue-50 text-blue-700' },
  COBERTURA: { label: 'Cobertura', clase: 'bg-purple-50 text-purple-700' },
  DOCUMENTO: { label: 'Documento', clase: 'bg-green-50 text-green-700' },
};

const ESTADOS = {
  ENVIADA: { icono: CheckCircle2, clase: 'text-green-700' },
  PENDIENTE: { icono: Clock, clase: 'text-gray-500' },
  FALLIDA: { icono: XCircle, clase: 'text-red-600' },
  IGNORADA: { icono: EyeOff, clase: 'text-gray-500' },
};

function PanelScheduler({ esAdmin, onEjecutado }) {
  const [estado, setEstado] = useState(null);
  const [corriendo, setCorriendo] = useState(null);

  const cargar = useCallback(() => {
    schedulerApi.estado().then(({ data }) => setEstado(data)).catch(() => setEstado({ activo: false, tareas: [] }));
  }, []);
  useEffect(cargar, [cargar]);

  const ejecutar = async (tarea) => {
    setCorriendo(tarea);
    try {
      const { data } = await schedulerApi.ejecutar(tarea);
      const r = data.resultado?.resultado ?? {};
      if (data.resultado?.ok === false) toast.error(`La tarea falló: ${data.resultado.error ?? 'ver logs'}`);
      else if (tarea === 'alertas') {
        toast.success(`Listo: ${r.alertas_creadas ?? 0} alertas nuevas, ${r.vencidas ?? 0} vencidas, ${r.por_vencer ?? 0} por vencer.`);
      } else toast.success('Tarea ejecutada.');
      cargar();
      onEjecutado?.();
    } catch (e) {
      toast.error(e.mensajeUsuario);
    } finally {
      setCorriendo(null);
    }
  };

  if (!estado) return <div className="ud-card"><Cargando alto="h-32" /></div>;

  return (
    <div className="ud-card p-5">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="font-bold text-gray-800">Programador de tareas</h2>
          <p className="text-xs text-gray-500">Zona horaria {estado.zona_horaria ?? 'America/Bogota'}</p>
        </div>
        <span className={`inline-flex items-center gap-1.5 text-xs font-semibold px-2.5 py-1 rounded-full ${
          estado.activo ? 'bg-green-50 text-green-700' : 'bg-red-50 text-red-700'}`}>
          <span className={`w-2 h-2 rounded-full ${estado.activo ? 'bg-green-500 motion-safe:animate-pulse-dot' : 'bg-red-500'}`} />
          {estado.activo ? 'Activo' : 'Detenido'}
        </span>
      </div>
      <div className="space-y-3">
        {(estado.tareas ?? []).map((t) => {
          const info = TAREAS[t.id] ?? { nombre: t.id };
          const ultima = t.ultima_ejecucion;
          return (
            <div key={t.id} className="flex items-start gap-3 p-3 rounded-lg bg-gray-50">
              <div className="flex-1 min-w-0">
                <p className="text-sm font-semibold text-gray-800">{info.nombre}</p>
                <p className="text-xs text-gray-500">{info.detalle}</p>
                <p className="text-[11px] text-gray-500 mt-1">
                  Próxima: {fechaHora(t.proxima_ejecucion)}
                  {ultima && (
                    <><br />Última: {haceCuanto(ultima.inicio)}, {ultima.ok ? 'correcta' : 'falló'}</>
                  )}
                </p>
              </div>
              {esAdmin && (
                <BotonCarga
                  className="btn-secondary !px-3 !py-1.5 text-xs"
                  cargando={corriendo === t.id}
                  disabled={!!corriendo}
                  onClick={() => ejecutar(t.id)}
                >
                  {corriendo !== t.id && <Play size={13} />} Ejecutar
                </BotonCarga>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default function AlertasPage() {
  const { esAdmin } = useAuth();
  const [stats, setStats] = useState(null);
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);
  const [filtros, setFiltros] = useState({ canal: '', tipo: '', estado: '', leida: '' });
  const [pagina, setPagina] = useState(1);

  const cargar = useCallback(() => {
    setError(null);
    const params = { pagina, por_pagina: 25 };
    Object.entries(filtros).forEach(([k, v]) => { if (v !== '') params[k] = v; });
    alertasApi.listar(params).then(({ data }) => setDatos(data)).catch((e) => setError(e.mensajeUsuario));
    alertasApi.stats().then(({ data }) => setStats(data)).catch(() => {});
  }, [filtros, pagina]);

  useEffect(cargar, [cargar]);

  const cambiarFiltro = (k, v) => {
    setPagina(1);
    setFiltros((f) => ({ ...f, [k]: v }));
  };

  const accion = async (alerta, cambios) => {
    try {
      await alertasApi.actualizar(alerta.id, cambios);
      cargar();
    } catch (e) {
      toast.error(e.mensajeUsuario);
    }
  };

  const correosOk = stats?.correos?.ENVIADA ?? 0;
  const correosMal = stats?.correos?.FALLIDA ?? 0;

  return (
    <div className="animate-fade-in">
      <DashboardHeader
        breadcrumb="IDEXUD · Motor de alertas"
        title="Alertas automáticas"
        subtitle="Cada mañana el sistema revisa todas las pólizas, actualiza su estado y avisa al supervisor, al corredor y a las áreas antes del vencimiento."
        stats={[
          { label: 'Sin leer', value: stats?.no_leidas, desc: 'en la campanita' },
          { label: 'Correos enviados', value: stats ? correosOk : null, desc: correosMal ? `${correosMal} fallidos` : 'sin fallos' },
          { label: 'Vencimiento', value: stats ? (stats.por_tipo?.VENCIMIENTO ?? 0) : null },
          { label: 'Vencidas', value: stats ? (stats.por_tipo?.VENCIDA ?? 0) : null },
          { label: 'Cartera', value: stats ? (stats.por_tipo?.CARTERA ?? 0) : null },
        ]}
      >
        <button onClick={cargar} className="btn-secondary">
          <RefreshCw size={14} /> Actualizar
        </button>
      </DashboardHeader>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-2 ud-card overflow-hidden">
          <div className="flex flex-wrap items-center gap-2 p-4 border-b border-gray-100">
            <select className="ud-input !w-auto text-sm" value={filtros.canal} onChange={(e) => cambiarFiltro('canal', e.target.value)}>
              <option value="">Todos los canales</option>
              <option value="SISTEMA">Notificación interna</option>
              <option value="EMAIL">Correo</option>
            </select>
            <select className="ud-input !w-auto text-sm" value={filtros.tipo} onChange={(e) => cambiarFiltro('tipo', e.target.value)}>
              <option value="">Todos los tipos</option>
              {Object.entries(TIPOS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
            </select>
            <select className="ud-input !w-auto text-sm" value={filtros.estado} onChange={(e) => cambiarFiltro('estado', e.target.value)}>
              <option value="">Todos los estados</option>
              {Object.keys(ESTADOS).map((k) => <option key={k} value={k}>{k.toLowerCase()}</option>)}
            </select>
            <select className="ud-input !w-auto text-sm" value={filtros.leida} onChange={(e) => cambiarFiltro('leida', e.target.value)}>
              <option value="">Leídas y sin leer</option>
              <option value="false">Sin leer</option>
              <option value="true">Leídas</option>
            </select>
            <button
              className="ml-auto min-h-8 px-2 rounded-lg text-xs text-ud-naranja-fuerte font-semibold flex items-center gap-1 hover:underline whitespace-nowrap"
              onClick={() => alertasApi.marcarLeidas().then(cargar)}
            >
              <CheckCheck size={14} aria-hidden="true" /> Marcar todo como leído
            </button>
          </div>

          {error && <ErrorCaja mensaje={error} onReintentar={cargar} />}
          {!error && !datos && <Cargando />}
          {datos && datos.items.length === 0 && (
            <Vacio
              icono={Bell}
              titulo="No hay alertas con estos filtros"
              texto="Las alertas se generan todos los días a las 6:00 a. m. Un administrador puede ejecutar la tarea ahora desde el panel de la derecha."
            />
          )}
          {datos && datos.items.length > 0 && (
            <ul className="divide-y divide-gray-50">
              {datos.items.map((a) => {
                const tipo = TIPOS[a.tipo] ?? { label: a.tipo, clase: 'bg-gray-100 text-gray-600' };
                const est = ESTADOS[a.estado] ?? ESTADOS.PENDIENTE;
                const IconoEstado = est.icono;
                return (
                  <li key={a.id} className={`flex gap-3 px-4 py-3 ${a.leida ? '' : 'bg-ud-naranja-50/40'}`}>
                    <span className="mt-0.5 text-gray-500">
                      {a.canal === 'EMAIL' ? <Mail size={16} /> : <Bell size={16} />}
                    </span>
                    <div className="flex-1 min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className={`text-[11px] font-bold px-1.5 py-0.5 rounded ${tipo.clase}`}>{tipo.label}</span>
                        <Link to={`/polizas/${a.poliza_id}`} className="text-sm font-semibold text-gray-800 hover:text-ud-naranja-dark truncate">
                          {a.asunto}
                        </Link>
                      </div>
                      <p className="text-xs text-gray-500 mt-0.5 truncate">
                        {a.canal === 'EMAIL' ? `Para: ${a.destinatario}` : a.contratista}
                        {', '}{fechaHora(a.created_at)}
                      </p>
                      {a.mensaje_error && (
                        <p className="text-xs text-gray-500 mt-0.5 flex items-center gap-1">
                          <AlertTriangle size={12} /> {a.mensaje_error}
                        </p>
                      )}
                    </div>
                    <span className={`flex items-center gap-1 text-xs flex-shrink-0 self-start mt-2 ${est.clase}`} title={a.estado}>
                      <IconoEstado size={14} />
                    </span>
                    {a.canal === 'SISTEMA' && a.estado !== 'IGNORADA' && (
                      <div className="flex items-center gap-1 flex-shrink-0 self-start">
                        {!a.leida && (
                          <button className="min-h-8 rounded-lg text-xs text-gray-600 hover:text-gray-900 hover:bg-gray-100 px-2 transition-colors" onClick={() => accion(a, { leida: true })}>
                            Leída
                          </button>
                        )}
                        <button className="min-h-8 rounded-lg text-xs text-gray-600 hover:text-red-700 hover:bg-red-50 px-2 transition-colors" onClick={() => accion(a, { ignorar: true })}>
                          Ignorar
                        </button>
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
          {datos && datos.total > datos.por_pagina && (
            <div className="p-3 border-t border-gray-100">
              <Pagination
                pagina={pagina}
                paginas={Math.ceil(datos.total / datos.por_pagina)}
                total={datos.total}
                porPagina={datos.por_pagina}
                onChange={setPagina}
                unidad="alertas"
              />
            </div>
          )}
        </div>

        <div className="space-y-6">
          <PanelScheduler esAdmin={esAdmin} onEjecutado={cargar} />
          <div className="ud-card p-5 text-xs text-gray-500 space-y-2">
            <p className="font-bold text-gray-700 text-sm">¿A quién se avisa?</p>
            <p>• Supervisor del proyecto SIEXUD (correo principal del contrato).</p>
            <p>• Corredor de la póliza, para que tramite la renovación o el anexo.</p>
            <p>• Listas por área definidas en <Link to="/configuracion" className="text-ud-naranja-fuerte hover:underline">Configuración</Link>.</p>
            <p>Cada aviso se envía una sola vez por póliza, umbral y canal: no hay correos repetidos.</p>
          </div>
        </div>
      </div>
    </div>
  );
}
