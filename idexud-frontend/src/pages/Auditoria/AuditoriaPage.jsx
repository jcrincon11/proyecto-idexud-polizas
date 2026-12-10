/**
 * Bitácora de auditoría (N-03): quién cambió qué, cuándo, desde qué IP y
 * los valores antes/después. Se llena sola con un listener de SQLAlchemy,
 * así que ningún cambio por la API queda sin registrar.
 */
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { History } from 'lucide-react';
import DashboardHeader from '../../components/layout/DashboardHeader';
import Pagination from '../../components/ui/Pagination';
import { Cargando, ErrorCaja, Vacio } from '../../components/ui/Estados';
import { auditoriaApi } from '../../services/api';
import { fechaHora } from '../../utils/formato';

const ACCIONES = {
  CREAR: 'bg-green-50 text-green-700',
  ACTUALIZAR: 'bg-blue-50 text-blue-700',
  ELIMINAR: 'bg-red-50 text-red-700',
};

function valorCorto(v) {
  if (v === null || v === undefined || v === '') return '∅';
  const s = typeof v === 'object' ? JSON.stringify(v) : String(v);
  return s.length > 60 ? `${s.slice(0, 57)}…` : s;
}

export function Cambios({ cambios }) {
  if (!cambios) return null;
  const filas = Object.entries(cambios);
  if (!filas.length) return null;
  return (
    <ul className="mt-1 space-y-0.5">
      {filas.slice(0, 8).map(([campo, c]) => (
        <li key={campo} className="text-xs text-gray-500">
          <span className="font-semibold text-gray-600">{campo}</span>:{' '}
          {c && typeof c === 'object' && 'antes' in c ? (
            <>
              <span className="line-through text-gray-400">{valorCorto(c.antes)}</span> → <span className="text-gray-700">{valorCorto(c.despues)}</span>
            </>
          ) : valorCorto(c)}
        </li>
      ))}
      {filas.length > 8 && <li className="text-xs text-gray-400">… y {filas.length - 8} campos más</li>}
    </ul>
  );
}

export default function AuditoriaPage() {
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);
  const [pagina, setPagina] = useState(1);
  const [filtros, setFiltros] = useState({ usuario: '', entidad: '', accion: '' });
  const [aplicados, setAplicados] = useState(filtros);

  const cargar = useCallback(() => {
    setError(null);
    const params = { pagina, por_pagina: 50 };
    Object.entries(aplicados).forEach(([k, v]) => { if (v) params[k] = v; });
    auditoriaApi.listar(params).then(({ data }) => setDatos(data)).catch((e) => setError(e.mensajeUsuario));
  }, [pagina, aplicados]);
  useEffect(cargar, [cargar]);

  const aplicar = (e) => {
    e.preventDefault();
    setPagina(1);
    setAplicados(filtros);
  };

  return (
    <div className="animate-fade-in">
      <DashboardHeader
        breadcrumb="IDEXUD · Sistema"
        title="Auditoría"
        subtitle="Registro inalterable de cada cambio: usuario, fecha, IP y valores antes y después."
        stats={datos ? [{ label: 'Eventos', value: datos.total.toLocaleString('es-CO') }] : []}
      />
      <div className="ud-card overflow-hidden">
        <form onSubmit={aplicar} className="flex flex-wrap gap-2 p-4 border-b border-gray-100">
          <input className="ud-input !w-56" placeholder="Usuario (correo)" value={filtros.usuario}
                 onChange={(e) => setFiltros({ ...filtros, usuario: e.target.value })} />
          <select className="ud-input !w-auto" value={filtros.entidad} onChange={(e) => setFiltros({ ...filtros, entidad: e.target.value })}>
            <option value="">Todas las entidades</option>
            {['poliza', 'anexo', 'documento', 'siniestro', 'checklist', 'corredor', 'aseguradora', 'requisito_cobertura', 'configuracion'].map((e) => (
              <option key={e} value={e}>{e}</option>
            ))}
          </select>
          <select className="ud-input !w-auto" value={filtros.accion} onChange={(e) => setFiltros({ ...filtros, accion: e.target.value })}>
            <option value="">Todas las acciones</option>
            {['CREAR', 'ACTUALIZAR', 'ELIMINAR', 'GENERAR_EXPEDIENTE'].map((a) => <option key={a} value={a}>{a.toLowerCase()}</option>)}
          </select>
          <button className="btn-secondary" type="submit">Filtrar</button>
        </form>
        {error && <ErrorCaja mensaje={error} onReintentar={cargar} />}
        {!error && !datos && <Cargando />}
        {datos && datos.items.length === 0 && <Vacio icono={History} titulo="Sin eventos con estos filtros" />}
        {datos && datos.items.length > 0 && (
          <ul className="divide-y divide-gray-50">
            {datos.items.map((ev) => (
              <li key={ev.id} className="flex gap-4 px-4 py-3">
                <span className="w-36 flex-shrink-0 text-xs text-gray-500">{fechaHora(ev.fecha)}</span>
                <div className="flex-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`text-[10px] font-bold uppercase px-1.5 py-0.5 rounded ${ACCIONES[ev.accion] ?? 'bg-gray-100 text-gray-600'}`}>
                      {ev.accion}
                    </span>
                    <span className="text-sm text-gray-800">{ev.descripcion}</span>
                    {ev.poliza_id && (
                      <Link to={`/polizas/${ev.poliza_id}`} className="text-xs text-ud-naranja hover:underline">ver póliza</Link>
                    )}
                  </div>
                  <Cambios cambios={ev.cambios} />
                </div>
                <span className="text-xs text-gray-500 text-right flex-shrink-0">
                  {ev.usuario}<br /><span className="text-gray-400">{ev.ip ?? ''}</span>
                </span>
              </li>
            ))}
          </ul>
        )}
        {datos && datos.total > 50 && (
          <div className="p-3 border-t border-gray-100">
            <Pagination pagina={pagina} paginas={Math.ceil(datos.total / 50)} total={datos.total} porPagina={50} onChange={setPagina} unidad="registros" />
          </div>
        )}
      </div>
    </div>
  );
}
