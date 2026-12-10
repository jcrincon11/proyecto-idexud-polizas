/**
 * Cruce con SECOP II (X-01) y contratos por departamento (X-05).
 *
 * El backend descarga de datos.gov.co (API Socrata abierta) los contratos
 * donde la Universidad Distrital es contratista, los empareja con los
 * proyectos SIEXUD y detecta: fecha de fin distinta, valor distinto,
 * prórrogas publicadas que no están registradas y pólizas que vencen antes
 * que el contrato (falta anexo).
 */
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import { RefreshCw, ExternalLink, Landmark, MapPin } from 'lucide-react';
import DashboardHeader from '../../components/layout/DashboardHeader';
import { Cargando, ErrorCaja, Vacio, BotonCarga } from '../../components/ui/Estados';
import Pagination from '../../components/ui/Pagination';
import MapaColombia from '../../components/secop/MapaColombia';
import { analiticaApi } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { haceCuanto, numero, pesosCorto } from '../../utils/formato';

const TIPOS = {
  PRORROGA_SIN_ANEXO: 'Póliza vence antes que el contrato',
  PRORROGA_NO_REGISTRADA: 'Prórroga en SECOP no registrada',
  FECHA_FIN: 'Fecha de fin distinta',
  VALOR: 'Valor distinto',
};

const SEVERIDAD = {
  alta: 'bg-red-50 text-red-700',
  media: 'bg-amber-50 text-amber-700',
  baja: 'bg-gray-100 text-gray-600',
};

function Departamentos() {
  const [filas, setFilas] = useState(null);
  useEffect(() => {
    analiticaApi.mapa().then(({ data }) => setFilas(data)).catch(() => setFilas([]));
  }, []);
  if (!filas) return <Cargando alto="h-32" />;
  const max = Math.max(1, ...filas.map((f) => f.valor_total));
  return (
    <>
    {filas.length > 0 && <div className="mb-5"><MapaColombia filas={filas} /></div>}
    <ul className="space-y-2.5">
      {filas.slice(0, 12).map((f) => (
        <li key={f.departamento} title={`${f.contratos} contratos · ${f.emparejados_siexud} emparejados con SIEXUD`}>
          <div className="flex justify-between text-xs mb-1 gap-2">
            <span className="text-gray-700 truncate"><MapPin size={11} className="inline -mt-0.5 mr-1 text-gray-400" />{f.departamento}</span>
            <span className="text-gray-500 flex-shrink-0">{pesosCorto(f.valor_total)} · {f.contratos}</span>
          </div>
          <div className="h-2 rounded-full bg-gray-100">
            <div className="h-2 rounded-full bg-ud-naranja" style={{ width: `${Math.max(2, (f.valor_total / max) * 100)}%` }} />
          </div>
        </li>
      ))}
      {filas.length === 0 && <li className="text-xs text-gray-400">Sin contratos descargados todavía.</li>}
    </ul>
    </>
  );
}

export default function SecopPage() {
  const { tieneRol } = useAuth();
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);
  const [tipo, setTipo] = useState('');
  const [pagina, setPagina] = useState(1);
  const POR_PAGINA = 20;
  // Al cambiar de tipo se vuelve a la primera página
  const elegirTipo = (t) => { setTipo(t); setPagina(1); };
  const [sincronizando, setSincronizando] = useState(false);

  const cargar = useCallback(() => {
    setError(null);
    analiticaApi.secopHallazgos().then(({ data }) => setDatos(data)).catch((e) => setError(e.mensajeUsuario));
  }, []);
  useEffect(cargar, [cargar]);

  const sincronizar = async () => {
    setSincronizando(true);
    try {
      const { data } = await analiticaApi.secopSincronizar();
      toast.success(`SECOP II: ${numero(data.contratos_descargados ?? 0)} contratos descargados, ${numero(data.emparejados_con_siexud ?? 0)} emparejados con SIEXUD.`);
      cargar();
    } catch (e) {
      toast.error(e.mensajeUsuario);
    } finally {
      setSincronizando(false);
    }
  };

  const visibles = useMemo(
    () => (datos?.hallazgos ?? []).filter((h) => !tipo || h.tipo === tipo),
    [datos, tipo],
  );

  return (
    <div className="animate-fade-in">
      <DashboardHeader
        breadcrumb="IDEXUD · Datos abiertos del Estado"
        title="Cruce con SECOP II"
        subtitle="Control automático: lo publicado en SECOP II contra lo registrado en SIEXUD y en las pólizas."
        stats={datos ? [
          { label: 'Contratos SECOP', value: numero(datos.contratos_secop), desc: 'de la Universidad Distrital' },
          { label: 'Emparejados', value: numero(datos.emparejados), desc: 'con un proyecto SIEXUD' },
          { label: 'Hallazgos', value: numero(datos.hallazgos.length) },
          { label: 'Actualizado', value: datos.ultima_sincronizacion ? haceCuanto(datos.ultima_sincronizacion) : 'nunca' },
        ] : []}
      >
        {tieneRol('PMO') && (
          <BotonCarga className="btn-secondary !bg-white/10 !text-white !border-white/20" cargando={sincronizando} onClick={sincronizar}>
            {!sincronizando && <RefreshCw size={14} />} Consultar SECOP II ahora
          </BotonCarga>
        )}
      </DashboardHeader>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-2 ud-card overflow-hidden">
          <div className="flex flex-wrap gap-2 p-4 border-b border-gray-100">
            <button onClick={() => elegirTipo('')}
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold border ${!tipo ? 'bg-ud-gris-900 text-white border-ud-gris-900' : 'bg-white text-gray-600 border-gray-200'}`}>
              Todos
            </button>
            {Object.entries(TIPOS).map(([k, label]) => (
              <button key={k} onClick={() => elegirTipo(k)}
                      className={`px-3 py-1.5 rounded-lg text-xs font-semibold border ${tipo === k ? 'bg-ud-gris-900 text-white border-ud-gris-900' : 'bg-white text-gray-600 border-gray-200'}`}>
                {label} {datos?.por_tipo?.[k] ? `(${datos.por_tipo[k]})` : ''}
              </button>
            ))}
          </div>
          {error && <ErrorCaja mensaje={error} onReintentar={cargar} />}
          {!error && !datos && <Cargando />}
          {datos && visibles.length === 0 && (
            <Vacio icono={Landmark} titulo="Sin hallazgos"
                   texto={datos.contratos_secop ? 'No hay diferencias de este tipo.' : 'Consulte SECOP II para descargar los contratos.'} />
          )}
          <ul className="divide-y divide-gray-50">
            {visibles.slice((pagina - 1) * POR_PAGINA, pagina * POR_PAGINA).map((h, i) => (
              <li key={i} className="px-4 py-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className={`text-[10px] font-bold uppercase px-1.5 py-0.5 rounded ${SEVERIDAD[h.severidad] ?? SEVERIDAD.baja}`}>{h.severidad}</span>
                  <span className="text-xs font-semibold text-gray-500">{TIPOS[h.tipo] ?? h.tipo}</span>
                </div>
                <p className="text-sm text-gray-800 mt-1">{h.mensaje}</p>
                <p className="text-xs text-gray-500 mt-0.5 flex flex-wrap gap-x-3">
                  <span className="truncate max-w-md">{h.proyecto}</span>
                  {h.poliza_id && <Link to={`/polizas/${h.poliza_id}`} className="text-ud-naranja hover:underline">Ver póliza</Link>}
                  {h.url_secop && (
                    <a href={h.url_secop} target="_blank" rel="noreferrer" className="text-ud-naranja hover:underline inline-flex items-center gap-1">
                      SECOP {h.contrato_secop} <ExternalLink size={11} />
                    </a>
                  )}
                </p>
              </li>
            ))}
          </ul>
          <div className="px-4 border-t border-gray-50">
            <Pagination pagina={pagina} paginas={Math.ceil(visibles.length / POR_PAGINA)} total={visibles.length}
                        porPagina={POR_PAGINA} onChange={setPagina} unidad="hallazgos" />
          </div>
        </div>
        <div className="ud-card p-5">
          <h2 className="font-bold text-gray-800 text-sm">Contratos por departamento</h2>
          <p className="text-xs text-gray-500 mb-4">Valor total de los contratos de la UD publicados en SECOP II.</p>
          <Departamentos />
        </div>
      </div>
    </div>
  );
}
