/**
 * Filtros del listado de pólizas (N-14): estado y tipo, accesos rápidos y
 * filtros guardados con nombre.
 *
 * Los filtros guardados se guardan en el navegador de cada usuario
 * (localStorage): son una comodidad personal, no datos del sistema.
 */
import { useState } from 'react';
import { Bookmark, BookmarkPlus, X } from 'lucide-react';

const CLAVE = 'idexud.filtrosPolizas';

export const ESTADOS = [
  ['ACTIVA', 'Activa'], ['POR_VENCER', 'Por vencer'], ['VENCIDA', 'Vencida'],
  ['RENOVADA', 'Renovada'], ['BORRADOR', 'Borrador'], ['PENDIENTE_REVISION', 'Pendiente de revisión'],
  ['ANULADA', 'Anulada'],
];

export const TIPOS = [
  ['CUMPLIMIENTO', 'Cumplimiento'], ['CALIDAD_SERVICIO', 'Calidad del servicio'],
  ['PAGO_SALARIOS', 'Pago de salarios'], ['ESTABILIDAD_OBRA', 'Estabilidad de obra'],
  ['CORRECTO_MANEJO', 'Correcto manejo'], ['RCE', 'Resp. civil extracontractual'],
  ['RESPONSABILIDAD_CIVIL', 'Responsabilidad civil'], ['OTRO', 'Otro'],
];

const RAPIDOS = [
  { nombre: 'Por vencer', filtros: { estado: 'POR_VENCER' } },
  { nombre: 'Vencidas', filtros: { estado: 'VENCIDA' } },
  { nombre: 'Cumplimiento vigentes', filtros: { estado: 'ACTIVA', tipo: 'CUMPLIMIENTO' } },
];

// Campos que forman parte de un filtro guardado
const CAMPOS = ['estado', 'tipo', 'busqueda', 'ordenar'];

function leerGuardados() {
  try {
    const datos = JSON.parse(localStorage.getItem(CLAVE) || '[]');
    return Array.isArray(datos) ? datos : [];
  } catch {
    return [];
  }
}

function escribirGuardados(lista) {
  try {
    localStorage.setItem(CLAVE, JSON.stringify(lista));
  } catch {
    /* navegador sin almacenamiento: el filtro dura lo que la sesión */
  }
}

function soloCampos(filtros) {
  return Object.fromEntries(CAMPOS.filter((c) => filtros[c]).map((c) => [c, filtros[c]]));
}

function iguales(a, b) {
  return JSON.stringify(soloCampos(a)) === JSON.stringify(soloCampos(b));
}

export default function FiltrosPolizas({ filtros, onCambiar }) {
  const [guardados, setGuardados] = useState(leerGuardados);
  const [nombrando, setNombrando] = useState(false);
  const [nombre, setNombre] = useState('');

  const hayFiltros = Boolean(filtros.estado || filtros.tipo || filtros.busqueda);

  const aplicar = (f) => onCambiar({ ordenar: filtros.ordenar, ...f });

  const guardar = () => {
    const limpio = nombre.trim();
    if (!limpio) return;
    const lista = [...guardados.filter((g) => g.nombre !== limpio), { nombre: limpio, filtros: soloCampos(filtros) }];
    setGuardados(lista);
    escribirGuardados(lista);
    setNombre('');
    setNombrando(false);
  };

  const borrar = (n) => {
    const lista = guardados.filter((g) => g.nombre !== n);
    setGuardados(lista);
    escribirGuardados(lista);
  };

  const chip = (activo) =>
    `inline-flex items-center gap-1 h-7 px-2.5 rounded-full border text-xs transition-colors ${
      activo ? 'bg-ud-gris-900 text-white border-ud-gris-900' : 'bg-white text-ud-gris border-gray-200 hover:border-ud-naranja'
    }`;

  return (
    <div className="px-5 py-2.5 bg-white border-b border-gray-100 flex flex-wrap items-center gap-2">
      <select aria-label="Filtrar por estado" value={filtros.estado ?? ''}
              onChange={(e) => onCambiar({ ...filtros, estado: e.target.value || undefined })}
              className="ud-input !w-auto h-8 py-1 text-sm cursor-pointer">
        <option value="">Todos los estados</option>
        {ESTADOS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
      <select aria-label="Filtrar por tipo" value={filtros.tipo ?? ''}
              onChange={(e) => onCambiar({ ...filtros, tipo: e.target.value || undefined })}
              className="ud-input !w-auto h-8 py-1 text-sm cursor-pointer">
        <option value="">Todos los tipos</option>
        {TIPOS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>

      <span className="w-px h-5 bg-gray-200 mx-1" aria-hidden />

      {RAPIDOS.map((r) => (
        <button key={r.nombre} className={chip(iguales(filtros, { ...r.filtros, ordenar: filtros.ordenar }))}
                onClick={() => aplicar(r.filtros)}>
          {r.nombre}
        </button>
      ))}
      {guardados.map((g) => (
        <span key={g.nombre} className={chip(iguales(filtros, g.filtros))}>
          <button className="inline-flex items-center gap-1" onClick={() => onCambiar({ ...g.filtros })}>
            <Bookmark size={11} /> {g.nombre}
          </button>
          <button onClick={() => borrar(g.nombre)} aria-label={`Borrar filtro ${g.nombre}`} className="opacity-60 hover:opacity-100">
            <X size={11} />
          </button>
        </span>
      ))}

      <div className="ml-auto flex items-center gap-2">
        {nombrando ? (
          <form onSubmit={(e) => { e.preventDefault(); guardar(); }} className="flex items-center gap-1.5">
            <input autoFocus value={nombre} maxLength={40} onChange={(e) => setNombre(e.target.value)}
                   placeholder="Nombre del filtro" className="ud-input !w-40 h-8 py-1 text-sm" />
            <button type="submit" className="h-8 px-3 rounded-lg bg-ud-naranja-fuerte text-white text-xs font-semibold">Guardar</button>
            <button type="button" onClick={() => setNombrando(false)} className="text-xs text-ud-gris-claro">Cancelar</button>
          </form>
        ) : (
          <>
            {hayFiltros && (
              <button onClick={() => setNombrando(true)} className="inline-flex items-center gap-1 text-xs text-ud-naranja-fuerte font-medium hover:underline">
                <BookmarkPlus size={13} /> Guardar filtro
              </button>
            )}
            {hayFiltros && (
              <button onClick={() => onCambiar({ ordenar: filtros.ordenar })} className="text-xs text-ud-gris-claro hover:text-ud-gris">
                Limpiar filtros
              </button>
            )}
          </>
        )}
      </div>
    </div>
  );
}
