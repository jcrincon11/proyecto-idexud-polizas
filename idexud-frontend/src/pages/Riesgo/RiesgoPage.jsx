/**
 * Índice de riesgo (X-02): puntaje 0-100 por póliza y por contrato que combina
 * días para vencer, cobertura faltante, cartera en mora, valor asegurado e
 * historial del corredor/aseguradora. Pasa de registrar datos a priorizar.
 */
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Gauge, Info } from 'lucide-react';
import DashboardHeader from '../../components/layout/DashboardHeader';
import { Cargando, ErrorCaja, Vacio, NivelRiesgo, Semaforo } from '../../components/ui/Estados';
import { analiticaApi } from '../../services/api';
import { pesosCorto, tipoPoliza } from '../../utils/formato';

const FACTORES = {
  vencimiento: 'Vencimiento',
  cobertura: 'Cobertura',
  cartera: 'Cartera',
  valor: 'Valor',
  historial: 'Historial',
};

function Factores({ factores, pesos }) {
  return (
    <div className="flex gap-1.5">
      {Object.entries(FACTORES).map(([k, label]) => {
        const v = factores?.[k] ?? 0;
        return (
          <div key={k} className="w-12" title={`${label}: ${Math.round(v)}/100 (peso ${pesos?.[k] ?? 0} %)`}>
            <div className="h-1.5 rounded-full bg-gray-100">
              <div className="h-1.5 rounded-full bg-ud-gris" style={{ width: `${Math.max(3, v)}%` }} />
            </div>
            <p className="text-[11px] text-gray-500 mt-0.5 truncate">{label}</p>
          </div>
        );
      })}
    </div>
  );
}

export default function RiesgoPage() {
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);
  const [vista, setVista] = useState('polizas');

  const cargar = useCallback(() => {
    setError(null);
    analiticaApi.riesgo().then(({ data }) => setDatos(data)).catch((e) => setError(e.mensajeUsuario));
  }, []);
  useEffect(cargar, [cargar]);

  const d = datos?.distribucion ?? {};

  return (
    <div className="animate-fade-in">
      <DashboardHeader
        breadcrumb="IDEXUD · Control"
        title="¿Qué atender primero?"
        subtitle="Ranking de exposición: un puntaje de 0 a 100 que explica por qué cada póliza o contrato está en riesgo."
        stats={datos ? [
          { label: 'Crítico', value: d.CRITICO ?? 0, desc: '70 o más' },
          { label: 'Alto', value: d.ALTO ?? 0, desc: '45 a 69' },
          { label: 'Medio', value: d.MEDIO ?? 0, desc: '25 a 44' },
          { label: 'Bajo', value: d.BAJO ?? 0, desc: 'menos de 25' },
        ] : []}
      />

      <div className="flex gap-2 mb-4">
        {[['polizas', 'Pólizas'], ['proyectos', 'Contratos']].map(([k, label]) => (
          <button key={k} onClick={() => setVista(k)}
                  className={`px-4 py-2 rounded-lg text-sm font-semibold border ${vista === k ? 'bg-ud-gris-900 text-white border-ud-gris-900' : 'bg-white text-gray-600 border-gray-200'}`}>
            {label}
          </button>
        ))}
        {datos && (
          <p className="ml-auto self-center text-xs text-gray-500 flex items-center gap-1">
            <Info size={12} /> Pesos: {Object.entries(datos.pesos).map(([k, v]) => `${FACTORES[k] ?? k} ${v} %`).join(' · ')}
          </p>
        )}
      </div>

      <div className="ud-card overflow-hidden">
        {error && <ErrorCaja mensaje={error} onReintentar={cargar} />}
        {!error && !datos && <Cargando texto="Calculando riesgo…" />}

        {datos && vista === 'polizas' && (
          datos.polizas.length === 0 ? <Vacio icono={Gauge} titulo="No hay pólizas para evaluar" /> : (
            <ul className="divide-y divide-gray-50">
              {datos.polizas.map((p, i) => (
                <li key={p.poliza_id} className="flex flex-wrap items-center gap-4 px-4 py-3">
                  <span className="w-6 text-xs font-bold text-gray-500">{i + 1}</span>
                  <NivelRiesgo nivel={p.nivel} puntaje={p.puntaje} />
                  <div className="flex-1 min-w-[260px]">
                    <Link to={`/polizas/${p.poliza_id}`} className="text-sm font-semibold text-gray-800 hover:text-ud-naranja-dark">
                      {p.numero_poliza}
                    </Link>
                    <span className="text-xs text-gray-500"> · {tipoPoliza(p.tipo)} · {pesosCorto(p.valor_asegurado)}</span>
                    <p className="text-xs text-gray-500 truncate">{p.contratista}</p>
                    <ul className="mt-1 space-y-0.5">
                      {p.razones.map((r, j) => <li key={j} className="text-xs text-gray-600">• {r}</li>)}
                    </ul>
                  </div>
                  <Factores factores={p.factores} pesos={datos.pesos} />
                </li>
              ))}
            </ul>
          )
        )}

        {datos && vista === 'proyectos' && (
          datos.proyectos.length === 0 ? (
            <Vacio icono={Gauge} titulo="Ningún contrato evaluado" texto="Los contratos aparecen cuando tienen pólizas vinculadas." />
          ) : (
            <ul className="divide-y divide-gray-50">
              {datos.proyectos.map((p, i) => (
                <li key={p.proyecto_siexud_id} className="flex items-center gap-4 px-4 py-3">
                  <span className="w-6 text-xs font-bold text-gray-500">{i + 1}</span>
                  <NivelRiesgo nivel={p.nivel} puntaje={p.puntaje} />
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-semibold text-gray-800 truncate">{p.proyecto}</p>
                    <p className="text-xs text-gray-500">Póliza más expuesta: {p.poliza_mas_riesgosa}</p>
                  </div>
                  {p.semaforo_cobertura && <Semaforo valor={p.semaforo_cobertura} />}
                </li>
              ))}
            </ul>
          )
        )}
      </div>
    </div>
  );
}
