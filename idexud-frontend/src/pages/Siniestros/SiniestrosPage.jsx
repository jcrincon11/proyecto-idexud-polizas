/**
 * Siniestros (N-05): reclamaciones a las aseguradoras.
 * Flujo: REPORTADO → EN_INVESTIGACION → APROBADO → PAGADO
 *                                     ↘ NEGADO   (→ CERRADO)
 * Las transiciones válidas las decide el backend (transiciones_permitidas).
 *
 * <ListaSiniestros polizaId={...}/> se reutiliza en la pestaña de la póliza.
 */
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import { Plus, LifeBuoy } from 'lucide-react';
import DashboardHeader from '../../components/layout/DashboardHeader';
import Pagination from '../../components/ui/Pagination';
import { Cargando, ErrorCaja, Vacio, BotonCarga, Modal } from '../../components/ui/Estados';
import { siniestrosApi } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { fecha, pesos, pesosCorto } from '../../utils/formato';

export const ESTADOS_SINIESTRO = {
  REPORTADO: { label: 'Reportado', clase: 'bg-blue-50 text-blue-700' },
  EN_INVESTIGACION: { label: 'En investigación', clase: 'bg-amber-50 text-amber-700' },
  APROBADO: { label: 'Aprobado', clase: 'bg-emerald-50 text-emerald-700' },
  PAGADO: { label: 'Pagado', clase: 'bg-green-100 text-green-800' },
  NEGADO: { label: 'Negado', clase: 'bg-red-50 text-red-700' },
  CERRADO: { label: 'Cerrado', clase: 'bg-gray-100 text-gray-600' },
};

const hoy = () => new Date().toISOString().slice(0, 10);

function FormSiniestro({ polizaId, onCerrar, onCreado }) {
  const [form, setForm] = useState({
    poliza_id: polizaId ?? '', numero_radicado: '', fecha_ocurrencia: hoy(), fecha_reporte: hoy(),
    descripcion: '', valor_reclamado: '',
  });
  const [guardando, setGuardando] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const guardar = async (e) => {
    e.preventDefault();
    setGuardando(true);
    try {
      await siniestrosApi.crear({
        ...form,
        poliza_id: Number(form.poliza_id),
        numero_radicado: form.numero_radicado || null,
        valor_reclamado: form.valor_reclamado === '' ? null : Number(form.valor_reclamado),
      });
      toast.success('Siniestro reportado.');
      onCreado();
    } catch (err) {
      toast.error(err.mensajeUsuario);
    } finally {
      setGuardando(false);
    }
  };

  return (
    <Modal titulo="Reportar siniestro" subtitulo="Queda en estado «Reportado» y se registra en la auditoría." onCerrar={onCerrar}>
      <form onSubmit={guardar} className="space-y-3">
        {!polizaId && (
          <label className="block">
            <span className="ud-label">ID de la póliza</span>
            <input required type="number" min="1" className="ud-input" value={form.poliza_id} onChange={set('poliza_id')} />
          </label>
        )}
        <div className="grid grid-cols-2 gap-3">
          <label className="block">
            <span className="ud-label">Fecha de ocurrencia</span>
            <input required type="date" className="ud-input" value={form.fecha_ocurrencia} onChange={set('fecha_ocurrencia')} />
          </label>
          <label className="block">
            <span className="ud-label">Fecha de reporte</span>
            <input required type="date" className="ud-input" value={form.fecha_reporte} onChange={set('fecha_reporte')} />
          </label>
          <label className="block">
            <span className="ud-label">Radicado aseguradora</span>
            <input className="ud-input" value={form.numero_radicado} onChange={set('numero_radicado')} placeholder="Opcional" />
          </label>
          <label className="block">
            <span className="ud-label">Valor reclamado</span>
            <input type="number" min="0" className="ud-input" value={form.valor_reclamado} onChange={set('valor_reclamado')} />
          </label>
        </div>
        <label className="block">
          <span className="ud-label">¿Qué pasó?</span>
          <textarea required minLength={5} rows={4} className="ud-input" value={form.descripcion} onChange={set('descripcion')} />
        </label>
        <div className="flex justify-end gap-2 pt-2">
          <button type="button" className="btn-secondary" onClick={onCerrar}>Cancelar</button>
          <BotonCarga cargando={guardando} type="submit">Reportar</BotonCarga>
        </div>
      </form>
    </Modal>
  );
}

function CambiarEstado({ siniestro, onCerrar, onGuardado }) {
  const [estado, setEstado] = useState(siniestro.transiciones_permitidas[0]);
  const [valorReconocido, setValorReconocido] = useState(siniestro.valor_reconocido ?? '');
  const [observaciones, setObservaciones] = useState('');
  const [guardando, setGuardando] = useState(false);

  const guardar = async (e) => {
    e.preventDefault();
    setGuardando(true);
    try {
      const cuerpo = { estado };
      if (['APROBADO', 'PAGADO'].includes(estado) && valorReconocido !== '') cuerpo.valor_reconocido = Number(valorReconocido);
      if (observaciones) cuerpo.observaciones = observaciones;
      await siniestrosApi.actualizar(siniestro.id, cuerpo);
      toast.success(`Siniestro: ${ESTADOS_SINIESTRO[estado].label}.`);
      onGuardado();
    } catch (err) {
      toast.error(err.mensajeUsuario);
    } finally {
      setGuardando(false);
    }
  };

  return (
    <Modal titulo="Avanzar siniestro" subtitulo={`Póliza ${siniestro.numero_poliza} · ${ESTADOS_SINIESTRO[siniestro.estado].label}`} onCerrar={onCerrar}>
      <form onSubmit={guardar} className="space-y-3">
        <div className="flex flex-wrap gap-2">
          {siniestro.transiciones_permitidas.map((t) => (
            <button key={t} type="button" onClick={() => setEstado(t)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold border ${estado === t ? 'border-ud-naranja bg-ud-naranja-50 text-ud-naranja' : 'border-gray-200 text-gray-600'}`}>
              {ESTADOS_SINIESTRO[t].label}
            </button>
          ))}
        </div>
        {['APROBADO', 'PAGADO'].includes(estado) && (
          <label className="block">
            <span className="ud-label">Valor reconocido por la aseguradora</span>
            <input type="number" min="0" className="ud-input" value={valorReconocido} onChange={(e) => setValorReconocido(e.target.value)} />
          </label>
        )}
        <label className="block">
          <span className="ud-label">Observaciones</span>
          <textarea rows={3} className="ud-input" value={observaciones} onChange={(e) => setObservaciones(e.target.value)} />
        </label>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onCerrar}>Cancelar</button>
          <BotonCarga cargando={guardando} type="submit">Guardar</BotonCarga>
        </div>
      </form>
    </Modal>
  );
}

export function ListaSiniestros({ polizaId, onResumen }) {
  const { tieneRol } = useAuth();
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);
  const [pagina, setPagina] = useState(1);
  const [estado, setEstado] = useState('');
  const [creando, setCreando] = useState(false);
  const [editando, setEditando] = useState(null);
  const puedeGestionar = tieneRol('JURIDICA');

  const cargar = useCallback(() => {
    setError(null);
    const params = { pagina, por_pagina: 20 };
    if (polizaId) params.poliza_id = polizaId;
    if (estado) params.estado = estado;
    siniestrosApi.listar(params)
      .then(({ data }) => {
        setDatos(data);
        onResumen?.(data.resumen);
      })
      .catch((e) => setError(e.mensajeUsuario));
  }, [pagina, polizaId, estado, onResumen]);
  useEffect(cargar, [cargar]);

  return (
    <div className="ud-card overflow-hidden">
      <div className="flex flex-wrap items-center gap-2 p-4 border-b border-gray-100">
        <select className="ud-input !w-auto" value={estado} onChange={(e) => { setPagina(1); setEstado(e.target.value); }}>
          <option value="">Todos los estados</option>
          {Object.entries(ESTADOS_SINIESTRO).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
        </select>
        {puedeGestionar && (
          <button className="btn-primary ml-auto" onClick={() => setCreando(true)}>
            <Plus size={15} /> Reportar siniestro
          </button>
        )}
      </div>
      {error && <ErrorCaja mensaje={error} onReintentar={cargar} />}
      {!error && !datos && <Cargando />}
      {datos && datos.items.length === 0 && (
        <Vacio icono={LifeBuoy} titulo="No hay siniestros registrados"
               texto="Cuando se presente un incumplimiento o daño cubierto, Jurídica lo reporta aquí y sigue la reclamación hasta el pago." />
      )}
      {datos && datos.items.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 text-[11px] uppercase tracking-wider text-gray-400">
              <tr>
                <th className="text-left px-4 py-2.5 font-semibold">Póliza</th>
                <th className="text-left px-4 py-2.5 font-semibold">Descripción</th>
                <th className="text-left px-4 py-2.5 font-semibold">Reportado</th>
                <th className="text-right px-4 py-2.5 font-semibold">Reclamado / reconocido</th>
                <th className="text-left px-4 py-2.5 font-semibold">Estado</th>
                <th />
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-50">
              {datos.items.map((s) => (
                <tr key={s.id} className="align-top">
                  <td className="px-4 py-3">
                    <Link to={`/polizas/${s.poliza_id}`} className="font-semibold text-gray-800 hover:text-ud-naranja">{s.numero_poliza}</Link>
                    <p className="text-xs text-gray-500">{s.aseguradora}</p>
                  </td>
                  <td className="px-4 py-3 max-w-xs">
                    <p className="text-gray-700 line-clamp-2">{s.descripcion}</p>
                    {s.numero_radicado && <p className="text-xs text-gray-400">Radicado {s.numero_radicado}</p>}
                  </td>
                  <td className="px-4 py-3 text-xs text-gray-600 whitespace-nowrap">
                    {fecha(s.fecha_reporte)}<br /><span className="text-gray-400">{s.dias_abierto} días</span>
                  </td>
                  <td className="px-4 py-3 text-right text-xs text-gray-700 whitespace-nowrap">
                    {pesos(s.valor_reclamado)}<br /><span className="text-gray-400">{pesos(s.valor_reconocido)}</span>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`text-xs font-semibold px-2 py-0.5 rounded-full ${ESTADOS_SINIESTRO[s.estado]?.clase}`}>
                      {ESTADOS_SINIESTRO[s.estado]?.label ?? s.estado}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    {puedeGestionar && s.transiciones_permitidas.length > 0 && (
                      <button className="text-xs font-semibold text-ud-naranja hover:underline" onClick={() => setEditando(s)}>
                        Avanzar
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {datos && datos.total > 20 && (
        <div className="p-3 border-t border-gray-100">
          <Pagination pagina={pagina} paginas={Math.ceil(datos.total / 20)} total={datos.total}
                      porPagina={20} onChange={setPagina} unidad="siniestros" />
        </div>
      )}
      {creando && <FormSiniestro polizaId={polizaId} onCerrar={() => setCreando(false)} onCreado={() => { setCreando(false); cargar(); }} />}
      {editando && <CambiarEstado siniestro={editando} onCerrar={() => setEditando(null)} onGuardado={() => { setEditando(null); cargar(); }} />}
    </div>
  );
}

export default function SiniestrosPage() {
  const [resumen, setResumen] = useState(null);
  const abiertos = resumen
    ? ['REPORTADO', 'EN_INVESTIGACION', 'APROBADO'].reduce((s, k) => s + (resumen.por_estado?.[k] ?? 0), 0)
    : null;

  return (
    <div className="animate-fade-in">
      <DashboardHeader
        breadcrumb="IDEXUD · Operación"
        title="Siniestros"
        subtitle="Reclamaciones a las aseguradoras: desde el reporte hasta la indemnización."
        stats={resumen ? [
          { label: 'Abiertos', value: abiertos },
          { label: 'Pagados', value: resumen.por_estado?.PAGADO ?? 0 },
          { label: 'Negados', value: resumen.por_estado?.NEGADO ?? 0 },
          { label: 'Reclamado', value: pesosCorto(resumen.valor_reclamado) },
          { label: 'Reconocido', value: pesosCorto(resumen.valor_reconocido) },
        ] : []}
      />
      <ListaSiniestros onResumen={setResumen} />
    </div>
  );
}
