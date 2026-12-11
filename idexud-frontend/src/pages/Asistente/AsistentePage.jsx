/**
 * X-04: asistente de preguntas sobre las pólizas.
 * La IA solo arma un plan de búsqueda; el servidor lo valida y ejecuta una
 * consulta fija de solo lectura. La respuesta se redacta con datos reales.
 */
import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Sparkles, Send, Cpu, Cloud } from 'lucide-react';
import DashboardHeader from '../../components/layout/DashboardHeader';
import { BadgeEstado, BadgeTipo } from '../../components/ui/Badge';
import { asistenteApi } from '../../services/api';
import { fecha, pesos } from '../../utils/formato';

const EJEMPLOS = [
  '¿Qué pólizas de cumplimiento vencen en los próximos 60 días?',
  '¿Cuántas pólizas están vencidas?',
  '¿Cuánto suman las pólizas vigentes?',
  'Muéstrame las 5 pólizas de mayor valor',
];

function Proveedor({ modelo }) {
  if (!modelo) return null;
  const local = modelo.startsWith('ollama');
  const Icono = local ? Cpu : Cloud;
  return (
    <span className="inline-flex items-center gap-1 text-[11px] text-gray-500">
      <Icono size={11} /> {local ? 'IA local' : 'IA en la nube'} · {modelo.split(':').slice(1).join(':') || modelo}
    </span>
  );
}

function Respuesta({ r }) {
  return (
    <div className="ud-card p-4 space-y-3">
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm font-semibold text-gray-800">{r.respuesta}</p>
        <Proveedor modelo={r.modelo} />
      </div>
      {r.plan?.explicacion && <p className="text-xs text-gray-500">Busqué: {r.plan.explicacion}</p>}
      {r.plan?.accion === 'listar' && r.filas.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="text-gray-500 text-left">
              <tr><th className="py-1.5 pr-3">Póliza</th><th className="pr-3">Tipo</th><th className="pr-3">Estado</th>
                <th className="pr-3">Aseguradora</th><th className="pr-3">Vence</th><th className="text-right">Valor asegurado</th></tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {r.filas.map((f) => (
                <tr key={f.id}>
                  <td className="py-1.5 pr-3"><Link to={`/polizas/${f.id}`} className="text-ud-naranja-fuerte hover:underline font-medium">{f.numero_poliza}</Link></td>
                  <td className="pr-3"><BadgeTipo tipo={f.tipo} /></td>
                  <td className="pr-3"><BadgeEstado estado={f.estado} /></td>
                  <td className="pr-3 text-gray-600 truncate max-w-[180px]">{f.aseguradora ?? '—'}</td>
                  <td className="pr-3 text-gray-600 whitespace-nowrap">{fecha(f.vigencia_hasta)}
                    <span className="text-gray-500"> ({f.dias >= 0 ? `en ${f.dias} d` : `hace ${-f.dias} d`})</span></td>
                  <td className="text-right text-gray-700">{pesos(f.valor_asegurado)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default function AsistentePage() {
  const [pregunta, setPregunta] = useState('');
  const [historial, setHistorial] = useState([]);
  const [pensando, setPensando] = useState(false);
  const [estado, setEstado] = useState(null);
  const fin = useRef(null);

  useEffect(() => { asistenteApi.estado().then(({ data }) => setEstado(data)).catch(() => setEstado(null)); }, []);
  useEffect(() => { fin.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }); }, [historial, pensando]);

  const enviar = async (texto) => {
    const q = (texto ?? pregunta).trim();
    if (q.length < 3 || pensando) return;
    setPregunta('');
    setPensando(true);
    try {
      const { data } = await asistenteApi.preguntar(q);
      setHistorial((h) => [...h, { pregunta: q, r: data }]);
    } catch (e) {
      const msg = e.response?.data?.detail;
      setHistorial((h) => [...h, { pregunta: q, error: typeof msg === 'string' ? msg : 'No se pudo responder. Intente de nuevo.' }]);
    } finally {
      setPensando(false);
    }
  };

  const sinIA = estado && !estado.disponible;

  return (
    <div className="space-y-5">
      <DashboardHeader
        breadcrumb="IDEXUD · Inteligencia artificial"
        title="Asistente"
        subtitle="Pregunte por las pólizas en sus palabras. Solo consulta: no cambia ningún dato."
      />

      {sinIA && (
        <div className="ud-card p-4 text-sm text-amber-800 bg-amber-50 border-amber-200">
          No hay un servicio de IA disponible. Configure GEMINI_API_KEY en el servidor o abra Ollama en este equipo.
        </div>
      )}

      {historial.length === 0 && !pensando && (
        <div className="ud-card p-5">
          <p className="text-sm text-gray-600 mb-3 flex items-center gap-2"><Sparkles size={15} className="text-ud-naranja-fuerte" /> Pruebe con:</p>
          <div className="flex flex-wrap gap-2">
            {EJEMPLOS.map((e) => (
              <button key={e} type="button" onClick={() => enviar(e)} disabled={sinIA} title={e}
                      className="max-w-full truncate whitespace-nowrap text-xs px-3 py-1.5 rounded-full border border-gray-300 text-gray-700 hover:border-ud-naranja hover:text-ud-naranja-dark transition-colors disabled:text-gray-500 disabled:cursor-not-allowed">
                {e}
              </button>
            ))}
          </div>
        </div>
      )}

      <div className="space-y-4">
        {historial.map((h, i) => (
          <div key={i} className="space-y-2">
            <div className="flex justify-end">
              <p className="max-w-[80%] bg-ud-naranja-fuerte text-white text-sm rounded-2xl rounded-br-sm px-4 py-2">{h.pregunta}</p>
            </div>
            {h.error
              ? <div className="ud-card p-4 text-sm text-red-700 bg-red-50 border-red-100">{h.error}</div>
              : <Respuesta r={h.r} />}
          </div>
        ))}
        {pensando && (
          <div className="ud-card p-4 text-sm text-gray-500 flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-ud-naranja motion-safe:animate-pulse" /> Pensando… (con la IA local puede tardar hasta un minuto)
          </div>
        )}
        <div ref={fin} />
      </div>

      <form className="ud-card p-3 flex gap-2 sticky bottom-4"
            onSubmit={(e) => { e.preventDefault(); enviar(); }}>
        <input value={pregunta} onChange={(e) => setPregunta(e.target.value)} maxLength={500}
               placeholder="Ej.: ¿qué pólizas de Seguros del Estado vencen este mes?"
               aria-label="Pregunta para el asistente"
               className="flex-1 text-sm px-3 py-2 rounded-lg border border-ud-borde-campo focus:outline-none focus:ring-2 focus:ring-ud-naranja/30 focus:border-ud-naranja" />
        <button type="submit" className="btn-primary inline-flex items-center gap-1.5" disabled={pensando || pregunta.trim().length < 3}>
          <Send size={14} /> Preguntar
        </button>
      </form>
    </div>
  );
}
