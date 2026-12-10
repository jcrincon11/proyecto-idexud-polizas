/**
 * Tablero ejecutivo (N-11): indicadores, vencimientos por mes, antigüedad de
 * cartera, concentración por aseguradora / corredor / tipo y calendario de
 * vencimientos. Exporta el calendario (.ics, X-08) y el informe PDF (N-13).
 */
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
} from 'recharts';
import {
  ShieldCheck, Wallet, AlertTriangle, CalendarDays, FileDown, CalendarPlus, Link2, Percent,
} from 'lucide-react';
import DashboardHeader from '../../components/layout/DashboardHeader';
import { Cargando, ErrorCaja, Metrica, BotonCarga } from '../../components/ui/Estados';
import { analiticaApi } from '../../services/api';
import { fecha, numero, pesos, pesosCorto, tipoPoliza } from '../../utils/formato';

const NARANJA = '#CC6628';
const GRID = '#EEF0F2';
const EJE = { fontSize: 11, fill: '#8A8F98' };
const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];

function etiquetaMes(ym) {
  const [y, m] = ym.split('-');
  return `${MESES[Number(m) - 1]} ${y.slice(2)}`;
}

function TooltipCaja({ active, payload, label, formatoEtiqueta }) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <div className="bg-white border border-gray-200 rounded-lg shadow-lg px-3 py-2 text-xs">
      <p className="font-semibold text-gray-800 mb-1">{formatoEtiqueta ? formatoEtiqueta(label) : label}</p>
      <p className="text-gray-600">{numero(d.polizas)} pólizas</p>
      <p className="text-gray-600">{pesos(d.valor)}</p>
    </div>
  );
}

function Tarjeta({ titulo, detalle, children }) {
  return (
    <div className="ud-card p-5">
      <h2 className="font-bold text-gray-800 text-sm">{titulo}</h2>
      {detalle && <p className="text-xs text-gray-500 mb-3">{detalle}</p>}
      {children}
    </div>
  );
}

function BarrasHorizontales({ filas }) {
  const max = Math.max(1, ...filas.map((f) => f.valor));
  return (
    <ul className="space-y-2.5">
      {filas.slice(0, 6).map((f) => (
        <li key={f.nombre} title={`${f.nombre}: ${pesos(f.valor)} · ${f.polizas} pólizas`}>
          <div className="flex justify-between gap-3 text-xs mb-1">
            <span className="text-gray-700 truncate">{f.etiqueta ?? f.nombre}</span>
            <span className="text-gray-500 flex-shrink-0">{pesosCorto(f.valor)} · {f.polizas}</span>
          </div>
          <div className="h-2 rounded-full bg-gray-100">
            <div className="h-2 rounded-full" style={{ width: `${Math.max(2, (f.valor / max) * 100)}%`, background: NARANJA }} />
          </div>
        </li>
      ))}
      {filas.length === 0 && <li className="text-xs text-gray-400">Sin datos.</li>}
    </ul>
  );
}

export default function TableroEjecutivo() {
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);
  const [descargando, setDescargando] = useState(null);

  const cargar = useCallback(() => {
    setError(null);
    analiticaApi.tablero().then(({ data }) => setDatos(data)).catch((e) => setError(e.mensajeUsuario));
  }, []);
  useEffect(cargar, [cargar]);

  const descargar = async (cual, fn) => {
    setDescargando(cual);
    try {
      await fn();
    } catch (e) {
      toast.error(e.mensajeUsuario ?? 'No se pudo descargar.');
    } finally {
      setDescargando(null);
    }
  };

  if (error) return <ErrorCaja mensaje={error} onReintentar={cargar} />;
  if (!datos) return <Cargando texto="Calculando indicadores…" />;

  const k = datos.kpis;
  const meses = datos.vencimientos_por_mes ?? [];
  const cartera = (datos.antiguedad_cartera ?? []).map((t) => ({
    ...t, tramo: t.tramo === 'sin_fecha' ? 'Sin fecha' : `${t.tramo} d`,
  }));
  const calendario = datos.calendario ?? [];

  return (
    <div className="animate-fade-in space-y-6">
      <DashboardHeader
        breadcrumb="IDEXUD · Dirección"
        title="Tablero ejecutivo"
        subtitle="Exposición, vencimientos y cartera en una sola vista."
      >
        <BotonCarga
          className="btn-secondary !bg-white/10 !text-white !border-white/20"
          cargando={descargando === 'ics'}
          onClick={() => descargar('ics', analiticaApi.calendarioIcs)}
        >
          <CalendarPlus size={14} /> Calendario (.ics)
        </BotonCarga>
        <BotonCarga cargando={descargando === 'pdf'} onClick={() => descargar('pdf', analiticaApi.informePdf)}>
          <FileDown size={14} /> Informe PDF
        </BotonCarga>
      </DashboardHeader>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Metrica icono={ShieldCheck} titulo="Valor asegurado vigente" valor={pesosCorto(k.valor_asegurado_vigente)}
                 detalle={`${numero(k.polizas_vigentes)} pólizas vigentes`} />
        <Metrica icono={AlertTriangle} color="#DC2626" titulo="Vencen en 30 días" valor={numero(k.vencen_30)}
                 detalle={`${numero(k.vencen_90)} en 90 días · ${numero(k.vencidas)} vencidas`} />
        <Metrica icono={Wallet} color="#2563EB" titulo="Cartera por recuperar" valor={pesosCorto(k.cartera_pendiente)}
                 detalle={`${numero(k.polizas_cartera_pendiente)} pólizas con reintegro pendiente`} />
        <Metrica icono={Percent} color="#059669" titulo="Contratos con cobertura completa"
                 valor={k.proyectos_cubiertos_pct == null ? '—' : `${Math.round(k.proyectos_cubiertos_pct)} %`}
                 detalle={k.proyectos_evaluados ? `${numero(k.proyectos_evaluados)} contratos evaluados` : 'Vincule pólizas a proyectos'} />
      </div>

      {k.polizas_sin_proyecto > 0 && (
        <div className="flex items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          <Link2 size={16} />
          <span className="flex-1">
            {numero(k.polizas_sin_proyecto)} pólizas vigentes no están vinculadas a un proyecto SIEXUD y quedan por fuera del semáforo de cobertura.
          </span>
          <Link to="/cobertura" className="font-semibold hover:underline">Revisar</Link>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <Tarjeta titulo="Vencimientos por mes" detalle="Pólizas vigentes que vencen en los próximos 12 meses (valor asegurado).">
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={meses} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} barCategoryGap="30%">
                  <CartesianGrid vertical={false} stroke={GRID} />
                  <XAxis dataKey="mes" tickFormatter={etiquetaMes} tick={EJE} axisLine={false} tickLine={false} />
                  <YAxis tickFormatter={(v) => numero(v)} allowDecimals={false} tick={EJE} axisLine={false} tickLine={false} width={32} />
                  <Tooltip cursor={{ fill: '#F5F5F5' }} content={<TooltipCaja formatoEtiqueta={etiquetaMes} />} />
                  <Bar dataKey="polizas" fill={NARANJA} radius={[4, 4, 0, 0]} maxBarSize={28} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Tarjeta>
        </div>
        <Tarjeta titulo="Antigüedad de la cartera" detalle="Días desde la orden de pago sin reintegro.">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={cartera} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} barCategoryGap="30%">
                <CartesianGrid vertical={false} stroke={GRID} />
                <XAxis dataKey="tramo" tick={EJE} axisLine={false} tickLine={false} />
                <YAxis allowDecimals={false} tick={EJE} axisLine={false} tickLine={false} width={28} />
                <Tooltip cursor={{ fill: '#F5F5F5' }} content={<TooltipCaja />} />
                <Bar dataKey="polizas" fill="#2563EB" radius={[4, 4, 0, 0]} maxBarSize={32} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Tarjeta>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Tarjeta titulo="Por aseguradora" detalle="Valor asegurado vigente">
          <BarrasHorizontales filas={datos.por_aseguradora ?? []} />
        </Tarjeta>
        <Tarjeta titulo="Por corredor" detalle="Valor asegurado vigente">
          <BarrasHorizontales filas={datos.por_corredor ?? []} />
        </Tarjeta>
        <Tarjeta titulo="Por tipo de amparo" detalle="Valor asegurado vigente">
          <BarrasHorizontales filas={(datos.por_tipo ?? []).map((f) => ({ ...f, etiqueta: tipoPoliza(f.nombre) }))} />
        </Tarjeta>
      </div>

      <Tarjeta titulo="Próximos vencimientos" detalle="Clic para abrir la póliza. Descargue el .ics para verlos en Google Calendar u Outlook.">
        {calendario.length === 0 ? (
          <p className="text-xs text-gray-400">No hay vencimientos próximos.</p>
        ) : (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-2">
            {calendario.slice(0, 18).map((c) => (
              <Link
                key={c.poliza_id}
                to={`/polizas/${c.poliza_id}`}
                className="flex items-center gap-3 p-2.5 rounded-lg border border-gray-100 hover:border-ud-naranja/40 hover:bg-ud-naranja-50/50"
              >
                <span className={`w-12 text-center rounded-md py-1 text-[11px] font-bold ${
                  c.dias <= 7 ? 'bg-red-50 text-red-700' : c.dias <= 30 ? 'bg-amber-50 text-amber-700' : 'bg-gray-100 text-gray-600'}`}>
                  {c.dias} d
                </span>
                <span className="min-w-0">
                  <span className="block text-sm font-semibold text-gray-800 truncate">{c.numero_poliza}</span>
                  <span className="block text-xs text-gray-500 truncate">
                    <CalendarDays size={11} className="inline -mt-0.5 mr-1" />{fecha(c.fecha)} · {tipoPoliza(c.tipo)}
                  </span>
                </span>
              </Link>
            ))}
          </div>
        )}
      </Tarjeta>
    </div>
  );
}
