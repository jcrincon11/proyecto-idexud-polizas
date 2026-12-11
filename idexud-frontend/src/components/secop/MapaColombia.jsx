/**
 * X-05: mapa de Colombia coloreado por el valor de los contratos de la UD
 * publicados en SECOP II (GET /mapa/departamentos). Escala logarítmica,
 * porque Bogotá concentra casi todo el valor y aplastaría a los demás.
 */
import { useMemo, useState } from 'react';
import { DEPARTAMENTOS, VIEWBOX } from '../../data/departamentosSvg';
import { numero, pesosCorto } from '../../utils/formato';

// Nombres de la API ("Distrito Capital de Bogotá") → claves del mapa ("BOGOTA")
function clave(nombre) {
  const n = nombre.normalize('NFD').replace(/[̀-ͯ]/g, '').toUpperCase().trim();
  if (n.includes('BOGOTA')) return 'BOGOTA';
  if (n.includes('SAN ANDRES')) return 'SAN ANDRES';
  return n;
}

// 5 tonos del naranja institucional, de claro a oscuro
const TONOS = ['#FBE3D3', '#F4BC97', '#E8935F', '#CC6628', '#8F4318'];

export default function MapaColombia({ filas }) {
  const [activo, setActivo] = useState(null);

  const { porClave, max } = useMemo(() => {
    const m = {};
    filas.forEach((f) => { m[clave(f.departamento)] = f; });
    return { porClave: m, max: Math.max(1, ...filas.map((f) => f.valor_total || 0)) };
  }, [filas]);

  const color = (f) => {
    if (!f || !f.valor_total) return '#EEF0F2';
    const t = Math.log10(f.valor_total) / Math.log10(max); // 0..1
    return TONOS[Math.min(TONOS.length - 1, Math.max(0, Math.floor(t * TONOS.length - 1.5)))];
  };

  const sinUbicar = filas.filter((f) => !DEPARTAMENTOS.some((d) => d.clave === clave(f.departamento)));
  const info = activo && (porClave[activo.clave] ?? { departamento: activo.nombre });

  return (
    <div>
      <div className="relative">
        <svg viewBox={VIEWBOX} className="w-full h-auto max-h-[420px]" role="img"
             aria-label="Mapa de Colombia por valor de contratos en SECOP II">
          {DEPARTAMENTOS.map((d) => {
            const f = porClave[d.clave];
            return (
              <path key={d.clave} d={d.d} fill={color(f)}
                    stroke={activo?.clave === d.clave ? '#1F2937' : '#FFFFFF'}
                    strokeWidth={activo?.clave === d.clave ? 1.6 : 0.6}
                    className="cursor-pointer transition-[fill]"
                    onMouseEnter={() => setActivo(d)} onMouseLeave={() => setActivo(null)}
                    onClick={() => setActivo(d)}>
                <title>{f ? `${d.nombre}: ${pesosCorto(f.valor_total)} · ${f.contratos} contratos` : d.nombre}</title>
              </path>
            );
          })}
        </svg>
        {info && (
          <div className="absolute top-2 left-2 bg-white/95 border border-gray-200 rounded-lg shadow-sm px-3 py-2 text-xs pointer-events-none">
            <p className="font-semibold text-gray-800">{activo.nombre}</p>
            {info.contratos ? (
              <>
                <p className="text-gray-600">{pesosCorto(info.valor_total)} · {numero(info.contratos)} contratos</p>
                <p className="text-gray-500">{numero(info.emparejados_siexud)} en SIEXUD · {numero(info.polizas_activas)} pólizas activas</p>
              </>
            ) : <p className="text-gray-500">Sin contratos en SECOP II</p>}
          </div>
        )}
      </div>
      <div className="flex items-center gap-2 mt-2 text-[11px] text-gray-500">
        <span>Menos</span>
        {TONOS.map((t) => <span key={t} className="w-5 h-2.5 rounded-sm" style={{ background: t }} />)}
        <span>Más valor</span>
        <span className="ml-2 inline-flex items-center gap-1"><span className="w-3 h-2.5 rounded-sm bg-ud-gris-100 border border-gray-200" /> Sin contratos</span>
      </div>
      {sinUbicar.length > 0 && (
        <p className="text-[11px] text-gray-500 mt-1">
          Sin ubicar en el mapa: {sinUbicar.map((f) => `${f.departamento} (${f.contratos})`).join(', ')}
        </p>
      )}
    </div>
  );
}
