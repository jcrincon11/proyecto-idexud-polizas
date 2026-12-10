/**
 * Lectura del PDF de la póliza con IA (N-07).
 * El usuario sube el PDF; Claude propone los campos y, para cada uno, el
 * fragmento del documento del que salió. Los valores se copian al formulario
 * para que la persona los revise antes de guardar: nada se guarda solo.
 */
import { useRef, useState } from 'react';
import { toast } from 'sonner';
import { Sparkles, Loader2, ChevronDown, ChevronUp, Quote } from 'lucide-react';
import { polizasApi } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { pesos, fecha } from '../../utils/formato';

const ETIQUETAS = {
  numero_poliza: 'Número de póliza',
  tipo: 'Tipo de amparo',
  aseguradora: 'Aseguradora',
  tomador: 'Tomador / contratista',
  numero_contrato: 'Contrato',
  vigencia_desde: 'Vigencia desde',
  vigencia_hasta: 'Vigencia hasta',
  valor_asegurado: 'Valor asegurado',
  valor_prima: 'Prima',
  valor_contrato: 'Valor del contrato',
};

const MONTOS = new Set(['valor_asegurado', 'valor_prima', 'valor_contrato']);
const FECHAS = new Set(['vigencia_desde', 'vigencia_hasta']);

export default function LecturaIA({ onAplicar }) {
  const { funciones, tieneRol } = useAuth();
  const [leyendo, setLeyendo] = useState(false);
  const [resultado, setResultado] = useState(null);
  const [abierto, setAbierto] = useState(true);
  const input = useRef(null);

  if (!tieneRol('PMO', 'JURIDICA')) return null;

  const leer = async (archivo) => {
    if (!archivo) return;
    setLeyendo(true);
    setResultado(null);
    try {
      const { data } = await polizasApi.extraerPdf(archivo);
      setResultado(data);
      setAbierto(true);
      if (!data.es_poliza) {
        toast.warning('El documento no parece una póliza. Revise los datos con cuidado.');
      }
      onAplicar(data);
      toast.success('Formulario prellenado. Revise cada campo antes de guardar.');
    } catch (e) {
      toast.error(e.mensajeUsuario);
    } finally {
      setLeyendo(false);
      if (input.current) input.current.value = '';
    }
  };

  const campos = resultado?.campos ?? {};

  return (
    <div className="rounded-xl border border-purple-200 bg-gradient-to-br from-purple-50 to-white p-4">
      <div className="flex items-center gap-3">
        <span className="w-9 h-9 rounded-lg bg-purple-600 text-white flex items-center justify-center flex-shrink-0">
          <Sparkles size={17} />
        </span>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-bold text-gray-800">Llenar desde el PDF</p>
          <p className="text-xs text-gray-500">
            {funciones.ia
              ? 'La IA lee la póliza y propone los datos con la evidencia del documento.'
              : 'No disponible: falta configurar ANTHROPIC_API_KEY en el servidor.'}
          </p>
        </div>
        <button
          type="button"
          disabled={!funciones.ia || leyendo}
          onClick={() => input.current?.click()}
          className="inline-flex items-center gap-2 px-3 py-2 rounded-lg bg-purple-600 text-white text-sm font-semibold hover:bg-purple-700 disabled:opacity-50"
        >
          {leyendo ? <Loader2 size={15} className="animate-spin" /> : <Sparkles size={15} />}
          {leyendo ? 'Leyendo…' : 'Subir PDF'}
        </button>
        <input ref={input} type="file" accept=".pdf,image/png,image/jpeg" className="hidden"
               onChange={(e) => leer(e.target.files?.[0])} />
      </div>

      {resultado && (
        <div className="mt-3">
          <button type="button" onClick={() => setAbierto(!abierto)}
                  className="text-xs font-semibold text-purple-700 flex items-center gap-1">
            {abierto ? <ChevronUp size={13} /> : <ChevronDown size={13} />} ¿De dónde salió cada dato?
          </button>
          {abierto && (
            <ul className="mt-2 space-y-1.5 max-h-56 overflow-y-auto pr-1">
              {Object.entries(ETIQUETAS).map(([k, label]) => {
                const c = campos[k];
                if (!c) return null;
                const valor = !c.valor ? '—' : MONTOS.has(k) ? pesos(c.valor) : FECHAS.has(k) ? fecha(c.valor) : c.valor;
                return (
                  <li key={k} className="text-xs">
                    <span className="font-semibold text-gray-700">{label}:</span>{' '}
                    <span className={c.valor ? 'text-gray-900' : 'text-amber-700'}>{c.valor ? valor : 'no encontrado'}</span>
                    {c.evidencia && (
                      <span className="block text-gray-400 italic pl-3">
                        <Quote size={10} className="inline -mt-0.5 mr-1" />{c.evidencia}
                      </span>
                    )}
                  </li>
                );
              })}
              {resultado.amparos?.length > 0 && (
                <li className="text-xs pt-1">
                  <span className="font-semibold text-gray-700">Amparos:</span>
                  {resultado.amparos.map((a, i) => (
                    <span key={i} className="block text-gray-600 pl-3">
                      {a.nombre} · {pesos(a.valor_asegurado)} · {fecha(a.vigencia_desde)} – {fecha(a.vigencia_hasta)}
                    </span>
                  ))}
                </li>
              )}
              {resultado.observaciones && (
                <li className="text-xs text-amber-800 bg-amber-50 rounded p-2">{resultado.observaciones}</li>
              )}
              {(!resultado.sugerencias?.aseguradora_id || !resultado.sugerencias?.contratista_id) && (
                <li className="text-xs text-gray-500">
                  {!resultado.sugerencias?.aseguradora_id && 'La aseguradora no está registrada: selecciónela o créela. '}
                  {!resultado.sugerencias?.contratista_id && 'El contratista no se encontró: selecciónelo en la lista.'}
                </li>
              )}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
