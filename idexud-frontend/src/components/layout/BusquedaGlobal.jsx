/**
 * Búsqueda global (N-12): Ctrl+K abre una paleta que busca pólizas, proyectos,
 * corredores y aseguradoras por número, nombre o NIT (GET /buscar).
 * Flechas para moverse, Enter para abrir, Esc para cerrar.
 */
import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, FileText, FolderKanban, Users, Building2, Loader2 } from 'lucide-react';
import { analiticaApi } from '../../services/api';

const GRUPOS = [
  { clave: 'polizas', titulo: 'Pólizas', icono: FileText },
  { clave: 'proyectos', titulo: 'Proyectos SIEXUD', icono: FolderKanban },
  { clave: 'corredores', titulo: 'Corredores', icono: Users },
  { clave: 'aseguradoras', titulo: 'Aseguradoras', icono: Building2 },
];

export default function BusquedaGlobal({ onCerrar }) {
  const [q, setQ] = useState('');
  const [resultados, setResultados] = useState(null);
  const [cargando, setCargando] = useState(false);
  const [activo, setActivo] = useState(0);
  const navigate = useNavigate();
  const input = useRef(null);

  useEffect(() => input.current?.focus(), []);

  useEffect(() => {
    if (q.trim().length < 2) {
      setResultados(null);
      return undefined;
    }
    setCargando(true);
    const t = setTimeout(() => {
      analiticaApi
        .buscar(q.trim())
        .then(({ data }) => {
          setResultados(data);
          setActivo(0);
        })
        .catch(() => setResultados({}))
        .finally(() => setCargando(false));
    }, 250);
    return () => clearTimeout(t);
  }, [q]);

  const planos = useMemo(
    () => GRUPOS.flatMap((g) => (resultados?.[g.clave] ?? []).map((r) => ({ ...r, grupo: g }))),
    [resultados],
  );

  const abrir = (r) => {
    onCerrar();
    navigate(r.ruta);
  };

  const teclas = (e) => {
    if (e.key === 'Escape') onCerrar();
    else if (e.key === 'ArrowDown') {
      e.preventDefault();
      setActivo((a) => Math.min(a + 1, planos.length - 1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setActivo((a) => Math.max(a - 1, 0));
    } else if (e.key === 'Enter' && planos[activo]) abrir(planos[activo]);
  };

  // Posición de la primera fila de cada grupo en la lista plana (para las flechas)
  const inicioGrupo = {};
  let acumulado = 0;
  for (const g of GRUPOS) {
    inicioGrupo[g.clave] = acumulado;
    acumulado += resultados?.[g.clave]?.length ?? 0;
  }

  return (
    <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-start justify-center pt-24 px-4" onClick={onCerrar}>
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-xl overflow-hidden" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-3 px-4 border-b border-gray-100">
          {cargando ? <Loader2 size={18} className="animate-spin text-gray-400" /> : <Search size={18} className="text-gray-400" />}
          <input
            ref={input}
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={teclas}
            placeholder="Número de póliza, contrato, contratista, NIT, corredor…"
            className="flex-1 py-4 text-sm outline-none"
          />
          <kbd className="text-[10px] text-gray-400 border border-gray-200 rounded px-1.5 py-0.5">Esc</kbd>
        </div>
        <div className="max-h-[420px] overflow-y-auto">
          {q.trim().length < 2 && (
            <p className="text-xs text-gray-400 p-5">
              Escriba al menos 2 caracteres. Tolera errores de tipeo y tildes.
            </p>
          )}
          {resultados && planos.length === 0 && !cargando && (
            <p className="text-sm text-gray-500 p-5">Sin resultados para «{q}».</p>
          )}
          {GRUPOS.map((g) => {
            const filas = resultados?.[g.clave] ?? [];
            if (!filas.length) return null;
            const Icono = g.icono;
            return (
              <div key={g.clave} className="py-2">
                <p className="px-4 py-1 text-[10px] font-bold uppercase tracking-widest text-gray-400">{g.titulo}</p>
                {filas.map((r, k) => {
                  const i = inicioGrupo[g.clave] + k;
                  return (
                    <button
                      key={`${g.clave}-${r.id}`}
                      onMouseEnter={() => setActivo(i)}
                      onClick={() => abrir(r)}
                      className={`w-full flex items-center gap-3 px-4 py-2 text-left ${activo === i ? 'bg-ud-naranja-50' : ''}`}
                    >
                      <Icono size={16} className="text-gray-400 flex-shrink-0" />
                      <span className="min-w-0 flex-1">
                        <span className="block text-sm font-semibold text-gray-800 truncate">{r.titulo}</span>
                        <span className="block text-xs text-gray-500 truncate">{r.subtitulo}</span>
                      </span>
                      {r.estado && <span className="text-[10px] font-semibold text-gray-400">{r.estado}</span>}
                    </button>
                  );
                })}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
