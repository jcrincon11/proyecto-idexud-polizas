/**
 * Vinculación de la póliza con su contrato SIEXUD y cobertura del contrato.
 * El emparejamiento sugiere candidatos con puntaje y razones (número de
 * contrato, año, entidad, valor); una persona confirma.
 */
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import { Link2, Unlink, ExternalLink } from 'lucide-react';
import { Cargando, ErrorCaja, Semaforo, BotonCarga } from '../ui/Estados';
import { analiticaApi, polizasApi } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { fecha, pesos, tipoPoliza } from '../../utils/formato';

function Cobertura({ proyectoId }) {
  const [c, setC] = useState(null);
  const [secop, setSecop] = useState(null);
  useEffect(() => {
    analiticaApi.coberturaProyecto(proyectoId).then(({ data }) => setC(data)).catch(() => setC(false));
    analiticaApi.secopProyecto(proyectoId).then(({ data }) => setSecop(data)).catch(() => setSecop([]));
  }, [proyectoId]);
  if (c === null) return <Cargando alto="h-24" />;
  if (!c) return null;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <Semaforo valor={c.semaforo} etiqueta={`Cobertura del contrato: ${({ VERDE: 'completa', AMARILLO: 'parcial', ROJO: 'incompleta' })[c.semaforo] ?? 'sin datos'}`} />
        <Link to="/cobertura" className="text-xs text-ud-naranja hover:underline">Ver semáforo completo</Link>
      </div>
      <ul className="space-y-1.5">
        {c.amparos.map((a) => (
          <li key={a.tipo} className="flex items-start gap-2 text-sm">
            <Semaforo valor={a.semaforo} etiqueta={tipoPoliza(a.tipo)} />
            <span className="text-xs text-gray-500 mt-0.5">{a.problemas?.join(' ') || 'Cubierto.'}</span>
          </li>
        ))}
      </ul>
      {secop?.length > 0 && (
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-gray-400 mb-1">En SECOP II</p>
          {secop.map((s) => (
            <a key={s.id_contrato} href={s.url} target="_blank" rel="noreferrer"
               className="flex items-center gap-2 text-xs text-gray-600 hover:text-ud-naranja">
              <ExternalLink size={12} /> {s.referencia} · {s.nombre_entidad} · {pesos(s.valor)} · fin {fecha(s.fecha_fin)} · {s.estado}
            </a>
          ))}
        </div>
      )}
    </div>
  );
}

export default function ProyectoTab({ poliza, onCambio }) {
  const { tieneRol } = useAuth();
  const [sug, setSug] = useState(null);
  const [error, setError] = useState(null);
  const [guardando, setGuardando] = useState(null);
  const puedeVincular = tieneRol('PMO', 'JURIDICA');
  const vinculado = poliza.proyecto_siexud_id;

  const cargar = useCallback(() => {
    polizasApi.sugerenciasProyecto(poliza.id).then(({ data }) => setSug(data)).catch((e) => setError(e.mensajeUsuario));
  }, [poliza.id]);
  useEffect(cargar, [cargar]);

  const vincular = async (proyectoId) => {
    setGuardando(proyectoId ?? 'quitar');
    try {
      await polizasApi.vincularProyecto(poliza.id, proyectoId);
      toast.success(proyectoId ? 'Póliza vinculada al contrato.' : 'Vínculo eliminado.');
      onCambio?.();
    } catch (e) {
      toast.error(e.mensajeUsuario);
    } finally {
      setGuardando(null);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <div className="ud-card p-5">
        <h3 className="font-bold text-sm text-gray-800 mb-3">Contrato SIEXUD</h3>
        {vinculado ? (
          <>
            <p className="text-sm text-gray-800 font-semibold">
              {poliza.proyecto_siexud
                ? `${poliza.proyecto_siexud.numero_interno ?? ''} · ${poliza.proyecto_siexud.nombre ?? ''}`
                : `Proyecto #${vinculado}`}
            </p>
            {puedeVincular && (
              <BotonCarga className="btn-secondary !py-1.5 text-xs mt-3" cargando={guardando === 'quitar'} onClick={() => vincular(null)}>
                {guardando !== 'quitar' && <Unlink size={13} />} Desvincular
              </BotonCarga>
            )}
            <div className="mt-5 pt-5 border-t border-gray-100"><Cobertura proyectoId={vinculado} /></div>
          </>
        ) : (
          <p className="text-sm text-gray-500">
            Esta póliza no está vinculada a un contrato. Sin el vínculo no se puede verificar si cubre lo que el contrato exige.
          </p>
        )}
      </div>

      <div className="ud-card p-5">
        <h3 className="font-bold text-sm text-gray-800">Contratos candidatos</h3>
        <p className="text-xs text-gray-500 mb-3">Sugeridos por número de contrato, año, entidad y valor.</p>
        {error && <ErrorCaja mensaje={error} onReintentar={cargar} />}
        {!error && !sug && <Cargando alto="h-24" />}
        {sug && sug.candidatos.length === 0 && <p className="text-sm text-gray-400">No se encontraron candidatos.</p>}
        <ul className="space-y-3">
          {sug?.candidatos.map((c) => (
            <li key={c.proyecto_id} className={`rounded-lg border p-3 ${c.proyecto_id === vinculado ? 'border-green-300 bg-green-50/50' : 'border-gray-100'}`}>
              <div className="flex items-start gap-3">
                <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${c.puntaje >= 70 ? 'bg-green-100 text-green-700' : c.puntaje >= 45 ? 'bg-amber-100 text-amber-700' : 'bg-gray-100 text-gray-600'}`}>
                  {c.puntaje}
                </span>
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-semibold text-gray-800">{c.numero_interno} · {c.numero_externo ?? 's/n'} ({c.anio ?? '—'})</p>
                  <p className="text-xs text-gray-500 line-clamp-2">{c.nombre}</p>
                  <p className="text-xs text-gray-400">{c.entidad}</p>
                  <p className="text-[11px] text-gray-500 mt-1">{c.razones.join(' · ')}</p>
                </div>
                {puedeVincular && c.proyecto_id !== vinculado && (
                  <BotonCarga className="btn-secondary !px-2.5 !py-1 text-xs" cargando={guardando === c.proyecto_id}
                              disabled={!!guardando} onClick={() => vincular(c.proyecto_id)}>
                    {guardando !== c.proyecto_id && <Link2 size={12} />} Vincular
                  </BotonCarga>
                )}
              </div>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
