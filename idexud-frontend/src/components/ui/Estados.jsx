/**
 * Piezas pequeñas reutilizadas por las páginas: carga, vacío, error,
 * tarjeta de métrica, semáforo y botón con estado de carga.
 */
import { Loader2, Inbox, AlertTriangle } from 'lucide-react';

export function Cargando({ texto = 'Cargando…', alto = 'h-48' }) {
  return (
    <div className={`flex items-center justify-center gap-2 text-sm text-gray-400 ${alto}`}>
      <Loader2 size={18} className="animate-spin" /> {texto}
    </div>
  );
}

export function Vacio({ titulo = 'Sin resultados', texto, icono: Icono = Inbox, children }) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-14 px-6 gap-2">
      <Icono size={28} className="text-gray-300" />
      <p className="text-sm font-semibold text-gray-600">{titulo}</p>
      {texto && <p className="text-xs text-gray-400 max-w-sm">{texto}</p>}
      {children}
    </div>
  );
}

export function ErrorCaja({ mensaje, onReintentar }) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-12 gap-3">
      <AlertTriangle size={24} className="text-red-400" />
      <p className="text-sm text-red-700">{mensaje ?? 'No se pudo cargar la información.'}</p>
      {onReintentar && (
        <button className="btn-secondary" onClick={onReintentar}>Reintentar</button>
      )}
    </div>
  );
}

export function Metrica({ titulo, valor, detalle, icono: Icono, color = '#CC6628' }) {
  return (
    <div className="ud-card p-4 flex items-start gap-3">
      {Icono && (
        <span className="w-9 h-9 rounded-lg flex items-center justify-center flex-shrink-0"
              style={{ background: `${color}15`, color }}>
          <Icono size={18} />
        </span>
      )}
      <div className="min-w-0">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-gray-400">{titulo}</p>
        <p className="text-xl font-bold text-gray-900 leading-tight mt-0.5 truncate">{valor ?? '—'}</p>
        {detalle && <p className="text-xs text-gray-500 mt-0.5">{detalle}</p>}
      </div>
    </div>
  );
}

const SEMAFORO = {
  VERDE: { bg: 'bg-green-50', text: 'text-green-700', punto: 'bg-green-500', label: 'Cubierto' },
  AMARILLO: { bg: 'bg-amber-50', text: 'text-amber-700', punto: 'bg-amber-500', label: 'Parcial' },
  ROJO: { bg: 'bg-red-50', text: 'text-red-700', punto: 'bg-red-500', label: 'Falta' },
  GRIS: { bg: 'bg-gray-100', text: 'text-gray-600', punto: 'bg-gray-400', label: 'Sin datos' },
};

export function Semaforo({ valor, etiqueta }) {
  const c = SEMAFORO[valor] ?? SEMAFORO.GRIS;
  return (
    <span className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-xs font-semibold ${c.bg} ${c.text}`}>
      <span className={`w-2 h-2 rounded-full ${c.punto}`} />
      {etiqueta ?? c.label}
    </span>
  );
}

const NIVEL = {
  CRITICO: 'bg-red-600 text-white',
  ALTO: 'bg-red-50 text-red-700',
  MEDIO: 'bg-amber-50 text-amber-700',
  BAJO: 'bg-green-50 text-green-700',
};

export function NivelRiesgo({ nivel, puntaje }) {
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-bold ${NIVEL[nivel] ?? NIVEL.BAJO}`}>
      {puntaje != null && <span>{Math.round(puntaje)}</span>}
      <span className="font-semibold">{nivel}</span>
    </span>
  );
}

export function BotonCarga({ cargando, children, className = 'btn-primary', ...props }) {
  return (
    <button className={className} disabled={cargando || props.disabled} {...props}>
      {cargando && <Loader2 size={15} className="animate-spin" />}
      {children}
    </button>
  );
}

/** Ventana modal simple con encabezado y cierre. */
export function Modal({ titulo, subtitulo, onCerrar, children, ancho = 'max-w-lg' }) {
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/40 backdrop-blur-sm p-4 overflow-y-auto"
         onClick={onCerrar}>
      <div className={`bg-white rounded-2xl shadow-2xl w-full ${ancho} my-10`} onClick={(e) => e.stopPropagation()}>
        <div className="flex items-start justify-between gap-4 px-6 pt-5 pb-3 border-b border-gray-100">
          <div>
            <h2 className="text-lg font-bold text-gray-900">{titulo}</h2>
            {subtitulo && <p className="text-xs text-gray-500 mt-0.5">{subtitulo}</p>}
          </div>
          <button onClick={onCerrar} className="text-gray-400 hover:text-gray-700 text-xl leading-none" aria-label="Cerrar">×</button>
        </div>
        <div className="p-6">{children}</div>
      </div>
    </div>
  );
}
