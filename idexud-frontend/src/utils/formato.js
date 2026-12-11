// Formatos en español de Colombia, compartidos por todas las páginas.

const _cop = new Intl.NumberFormat('es-CO', {
  style: 'currency', currency: 'COP', maximumFractionDigits: 0,
});

export function pesos(v) {
  if (v === null || v === undefined || v === '') return '—';
  return _cop.format(Number(v));
}

/** $1,2 mil M / $350 M / $12.500 — compacto para tarjetas y ejes. */
export function pesosCorto(v) {
  const n = Number(v ?? 0);
  const abs = Math.abs(n);
  if (abs >= 1e12) return `$${(n / 1e12).toLocaleString('es-CO', { maximumFractionDigits: 1 })} B`;
  if (abs >= 1e9) return `$${(n / 1e9).toLocaleString('es-CO', { maximumFractionDigits: 1 })} mil M`;
  if (abs >= 1e6) return `$${(n / 1e6).toLocaleString('es-CO', { maximumFractionDigits: 1 })} M`;
  return _cop.format(n);
}

export function numero(v) {
  return Number(v ?? 0).toLocaleString('es-CO');
}

/** "2026-12-31" o ISO completo → "31/12/2026" (sin desfase de zona horaria). */
export function fecha(iso) {
  if (!iso) return '—';
  const [y, m, d] = String(iso).split('T')[0].split('-');
  return d && m && y ? `${d}/${m}/${y}` : '—';
}

export function fechaHora(iso) {
  if (!iso) return '—';
  return new Date(iso).toLocaleString('es-CO', {
    day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit',
  });
}

export function haceCuanto(iso) {
  if (!iso) return '';
  const seg = Math.round((Date.now() - new Date(iso).getTime()) / 1000);
  if (seg < 60) return 'hace un momento';
  const min = Math.round(seg / 60);
  if (min < 60) return `hace ${min} min`;
  const h = Math.round(min / 60);
  if (h < 24) return `hace ${h} h`;
  const d = Math.round(h / 24);
  return d === 1 ? 'ayer' : `hace ${d} días`;
}

export function tamanoArchivo(bytes) {
  if (!bytes) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
}

export const ETIQUETA_TIPO_POLIZA = {
  CUMPLIMIENTO: 'Cumplimiento',
  RCE: 'Resp. civil extracontractual',
  CALIDAD_SERVICIO: 'Calidad del servicio',
  PAGO_SALARIOS: 'Salarios y prestaciones',
  ESTABILIDAD_OBRA: 'Estabilidad de obra',
  CORRECTO_MANEJO: 'Buen manejo del anticipo',
  RESPONSABILIDAD_CIVIL: 'Responsabilidad civil',
  OTRO: 'Otro',
};

export const tipoPoliza = (t) => ETIQUETA_TIPO_POLIZA[t] ?? t ?? '—';
