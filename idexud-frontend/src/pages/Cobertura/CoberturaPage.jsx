/**
 * Validador de cobertura por contrato (N-08) + simulador de prórroga (X-06)
 * + expediente de auditoría del contrato (X-03).
 *
 * Para cada proyecto SIEXUD con pólizas vinculadas compara los amparos que
 * exige el contrato (porcentaje del valor y meses posteriores al fin) contra
 * lo que cubren las pólizas existentes.
 */
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import { ChevronDown, ChevronRight, FileArchive, Wand2, CalendarClock, Copy, Link2 } from 'lucide-react';
import DashboardHeader from '../../components/layout/DashboardHeader';
import { Cargando, ErrorCaja, Vacio, Semaforo, BotonCarga, Modal } from '../../components/ui/Estados';
import { analiticaApi } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { fecha, pesos, pesosCorto, tipoPoliza } from '../../utils/formato';

function Simulador({ proyecto, onCerrar }) {
  const [form, setForm] = useState({ meses_prorroga: 3, valor_adicion: 0 });
  const [resultado, setResultado] = useState(null);
  const [cargando, setCargando] = useState(false);

  const simular = async (e) => {
    e.preventDefault();
    setCargando(true);
    try {
      const { data } = await analiticaApi.simularProrroga({
        proyecto_id: proyecto.proyecto_id,
        meses_prorroga: Number(form.meses_prorroga) || 0,
        valor_adicion: Number(form.valor_adicion) || 0,
      });
      setResultado(data);
    } catch (err) {
      toast.error(err.mensajeUsuario);
    } finally {
      setCargando(false);
    }
  };

  const copiar = () => {
    navigator.clipboard.writeText(resultado.texto_solicitud);
    toast.success('Solicitud copiada. Péguela en el correo al corredor.');
  };

  return (
    <Modal
      titulo="Simulador de prórroga"
      subtitulo={`${proyecto.numero_interno} · ${proyecto.nombre}`}
      onCerrar={onCerrar}
      ancho="max-w-2xl"
    >
      <form onSubmit={simular} className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end">
        <label className="block">
          <span className="ud-label">Meses de prórroga</span>
          <input type="number" min="0" max="120" className="ud-input" value={form.meses_prorroga}
                 onChange={(e) => setForm({ ...form, meses_prorroga: e.target.value })} />
        </label>
        <label className="block">
          <span className="ud-label">Adición en pesos</span>
          <input type="number" min="0" step="1000000" className="ud-input" value={form.valor_adicion}
                 onChange={(e) => setForm({ ...form, valor_adicion: e.target.value })} />
        </label>
        <BotonCarga cargando={cargando} type="submit"><Wand2 size={14} /> Simular</BotonCarga>
      </form>
      <p className="text-xs text-gray-500 mt-2">
        Fin actual: {fecha(proyecto.fecha_fin_vigente)} · Valor actual: {pesos(proyecto.valor_vigente)}
      </p>

      {resultado && (
        <div className="mt-5 space-y-4">
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <span>Nuevo fin: <b>{fecha(resultado.escenario.nuevo_fin)}</b></span>
            <span>Nuevo valor: <b>{pesos(resultado.escenario.nuevo_valor)}</b></span>
            <span className="flex items-center gap-2">
              <Semaforo valor={resultado.semaforo_antes} etiqueta="Hoy" /> →
              <Semaforo valor={resultado.semaforo_despues} etiqueta="Con la prórroga" />
            </span>
          </div>
          {resultado.ajustes.length === 0 ? (
            <p className="text-sm text-green-700 bg-green-50 rounded-lg p-3">
              Las pólizas actuales siguen cubriendo el contrato con este escenario.
            </p>
          ) : (
            <>
              <ul className="space-y-2">
                {resultado.ajustes.map((a, i) => (
                  <li key={i} className="rounded-lg border border-gray-100 p-3 text-sm">
                    <p className="font-semibold text-gray-800">
                      {a.accion === 'EXPEDIR' ? 'Expedir póliza nueva' : `Anexo a la póliza ${a.numero_poliza}`}
                      <span className="font-normal text-gray-500"> · {tipoPoliza(a.tipo)}</span>
                    </p>
                    <p className="text-gray-600">{a.detalle}</p>
                    {a.corredor && <p className="text-xs text-gray-400 mt-1">Corredor: {a.corredor} {a.corredor_email && `(${a.corredor_email})`}</p>}
                  </li>
                ))}
              </ul>
              {resultado.texto_solicitud && (
                <div>
                  <div className="flex items-center justify-between mb-1">
                    <span className="ud-label !mb-0">Solicitud lista para enviar al corredor</span>
                    <button type="button" onClick={copiar} className="text-xs text-ud-naranja font-semibold flex items-center gap-1">
                      <Copy size={12} /> Copiar
                    </button>
                  </div>
                  <pre className="whitespace-pre-wrap text-xs bg-gray-50 rounded-lg p-3 text-gray-700 font-texto">{resultado.texto_solicitud}</pre>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </Modal>
  );
}

function FilaProyecto({ p, onSimular }) {
  const [abierto, setAbierto] = useState(false);
  const [zip, setZip] = useState(false);

  const expediente = async () => {
    setZip(true);
    try {
      await analiticaApi.expedienteProyecto(p.proyecto_id);
    } catch (e) {
      toast.error(e.mensajeUsuario);
    } finally {
      setZip(false);
    }
  };

  return (
    <div className="border-b border-gray-50 last:border-0">
      <button onClick={() => setAbierto(!abierto)} className="w-full flex items-center gap-3 px-4 py-3 text-left hover:bg-gray-50">
        {abierto ? <ChevronDown size={16} className="text-gray-400" /> : <ChevronRight size={16} className="text-gray-400" />}
        <Semaforo valor={p.semaforo} />
        <span className="flex-1 min-w-0">
          <span className="block text-sm font-semibold text-gray-800 truncate">
            {p.numero_interno} · {p.numero_externo ?? 's/n'} — {p.nombre}
          </span>
          <span className="block text-xs text-gray-500 truncate">
            {p.entidad} · {p.estado} · fin {fecha(p.fecha_fin_vigente)} · {pesosCorto(p.valor_vigente)}
          </span>
        </span>
        <span className="hidden md:flex gap-1">
          {p.amparos.map((a) => (
            <span key={a.tipo} title={`${tipoPoliza(a.tipo)}: ${a.semaforo}`}
                  className={`w-2.5 h-2.5 rounded-full ${{ VERDE: 'bg-green-500', AMARILLO: 'bg-amber-500', ROJO: 'bg-red-500' }[a.semaforo] ?? 'bg-gray-300'}`} />
          ))}
        </span>
      </button>
      {abierto && (
        <div className="px-4 pb-4 pl-11 space-y-3">
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-gray-400 uppercase tracking-wider">
                  <th className="py-2 pr-3 font-semibold">Amparo</th>
                  <th className="py-2 pr-3 font-semibold">Exige</th>
                  <th className="py-2 pr-3 font-semibold">Valor requerido / cubierto</th>
                  <th className="py-2 pr-3 font-semibold">Vigencia requerida / cubierta</th>
                  <th className="py-2 font-semibold">Pólizas</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-50">
                {p.amparos.map((a) => (
                  <tr key={a.tipo} className="align-top">
                    <td className="py-2 pr-3">
                      <Semaforo valor={a.semaforo} etiqueta={tipoPoliza(a.tipo)} />
                      {a.problemas?.map((m, i) => <p key={i} className="text-gray-500 mt-1">{m}</p>)}
                    </td>
                    <td className="py-2 pr-3 text-gray-600">
                      {a.porcentaje_valor} % + {a.meses_posteriores} meses
                      {!a.requisito_propio && <span className="block text-gray-400">(regla general)</span>}
                    </td>
                    <td className="py-2 pr-3 text-gray-600">{pesos(a.valor_requerido)}<br />{pesos(a.valor_cubierto)}</td>
                    <td className="py-2 pr-3 text-gray-600">{fecha(a.vigencia_requerida_hasta)}<br />{fecha(a.vigencia_cubierta_hasta)}</td>
                    <td className="py-2">
                      {a.polizas.length === 0 && <span className="text-red-600 font-semibold">Ninguna</span>}
                      {a.polizas.map((po) => (
                        <Link key={po.id} to={`/polizas/${po.id}`} className="block text-ud-naranja hover:underline">
                          {po.numero_poliza} <span className="text-gray-400">({po.estado.toLowerCase()})</span>
                        </Link>
                      ))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex flex-wrap gap-2">
            <button className="btn-secondary !py-1.5 text-xs" onClick={() => onSimular(p)}>
              <CalendarClock size={14} /> Simular prórroga
            </button>
            <BotonCarga className="btn-secondary !py-1.5 text-xs" cargando={zip} onClick={expediente}>
              {!zip && <FileArchive size={14} />} Expediente para auditoría (.zip)
            </BotonCarga>
          </div>
        </div>
      )}
    </div>
  );
}

export default function CoberturaPage() {
  const { esAdmin } = useAuth();
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);
  const [filtro, setFiltro] = useState('');
  const [texto, setTexto] = useState('');
  const [simulando, setSimulando] = useState(null);
  const [vinculando, setVinculando] = useState(false);

  const cargar = useCallback(() => {
    setError(null);
    analiticaApi.cobertura().then(({ data }) => setDatos(data)).catch((e) => setError(e.mensajeUsuario));
  }, []);
  useEffect(cargar, [cargar]);

  const vincular = async () => {
    setVinculando(true);
    try {
      const { data } = await analiticaApi.vincularTodas();
      toast.success(`${data.vinculadas} pólizas vinculadas automáticamente; ${data.con_sugerencia} quedan con sugerencia para revisar.`);
      cargar();
    } catch (e) {
      toast.error(e.mensajeUsuario);
    } finally {
      setVinculando(false);
    }
  };

  const visibles = useMemo(() => {
    const t = texto.trim().toLowerCase();
    return (datos?.proyectos ?? []).filter((p) =>
      (!filtro || p.semaforo === filtro)
      && (!t || `${p.numero_interno} ${p.numero_externo} ${p.nombre} ${p.entidad}`.toLowerCase().includes(t)));
  }, [datos, filtro, texto]);

  const r = datos?.resumen ?? {};

  return (
    <div className="animate-fade-in">
      <DashboardHeader
        breadcrumb="IDEXUD · Control"
        title="Semáforo de cobertura"
        subtitle="¿Cada contrato tiene las pólizas que exige, por el valor y el tiempo que exige?"
        stats={datos ? [
          { label: 'Rojo', value: r.ROJO ?? 0, desc: 'falta un amparo' },
          { label: 'Amarillo', value: r.AMARILLO ?? 0, desc: 'cubre menos valor o tiempo' },
          { label: 'Verde', value: r.VERDE ?? 0, desc: 'cubierto' },
          { label: 'Contratos', value: datos.proyectos.length },
        ] : []}
      >
        {esAdmin && (
          <BotonCarga className="btn-secondary !bg-white/10 !text-white !border-white/20" cargando={vinculando} onClick={vincular}>
            {!vinculando && <Link2 size={14} />} Vincular pólizas a contratos
          </BotonCarga>
        )}
      </DashboardHeader>

      <div className="ud-card overflow-hidden">
        <div className="flex flex-wrap gap-2 p-4 border-b border-gray-100">
          <input className="ud-input !w-72" placeholder="Buscar contrato, entidad…" value={texto} onChange={(e) => setTexto(e.target.value)} />
          {['', 'ROJO', 'AMARILLO', 'VERDE'].map((s) => (
            <button key={s || 'todos'} onClick={() => setFiltro(s)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold border ${filtro === s ? 'bg-ud-gris-900 text-white border-ud-gris-900' : 'bg-white text-gray-600 border-gray-200'}`}>
              {s ? s.charAt(0) + s.slice(1).toLowerCase() : 'Todos'}
            </button>
          ))}
        </div>
        {error && <ErrorCaja mensaje={error} onReintentar={cargar} />}
        {!error && !datos && <Cargando texto="Evaluando contratos…" />}
        {datos && visibles.length === 0 && (
          <Vacio
            titulo={datos.proyectos.length ? 'Ningún contrato con ese filtro' : 'Aún no hay contratos evaluados'}
            texto="Un contrato se evalúa cuando tiene al menos una póliza vinculada. Vincule pólizas desde su detalle (pestaña «Proyecto») o con el botón de vinculación automática."
          />
        )}
        {visibles.map((p) => <FilaProyecto key={p.proyecto_id} p={p} onSimular={setSimulando} />)}
      </div>

      {simulando && <Simulador proyecto={simulando} onCerrar={() => setSimulando(null)} />}
    </div>
  );
}
