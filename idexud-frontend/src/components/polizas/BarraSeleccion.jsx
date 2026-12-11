/**
 * Acciones masivas sobre las pólizas seleccionadas en el listado (N-14):
 *   - Exportar la selección a Excel.
 *   - Pedir el documento a los corredores (un enlace del portal y un correo
 *     por póliza). Solo PMO y Jurídica.
 */
import { useState } from 'react';
import { Download, Send, X, Loader2, CheckCircle2, AlertTriangle } from 'lucide-react';
import { reportesApi, polizasApi } from '../../services/api';

function VentanaPedirDocumento({ ids, onCerrar }) {
  const [dias, setDias] = useState(7);
  const [mensaje, setMensaje] = useState('');
  const [enviando, setEnviando] = useState(false);
  const [resultado, setResultado] = useState(null);
  const [error, setError] = useState(null);

  const enviar = async () => {
    setEnviando(true);
    setError(null);
    try {
      const { data } = await polizasApi.crearEnlacesEnBloque({
        ids, dias_vigencia: Number(dias), mensaje: mensaje.trim() || null,
      });
      setResultado(data);
    } catch (e) {
      setError(e.mensajeUsuario ?? 'No se pudieron crear las solicitudes.');
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" onClick={() => !enviando && onCerrar()}>
      <div className="bg-white rounded-xl shadow-2xl w-full max-w-lg p-6" onClick={(e) => e.stopPropagation()}>
        <h3 className="font-semibold text-ud-gris text-lg mb-1">Pedir documento a los corredores</h3>

        {!resultado ? (
          <>
            <p className="text-sm text-ud-gris-claro mb-4">
              Se creará un enlace seguro por póliza y se enviará al corredor de cada una
              ({ids.length} {ids.length === 1 ? 'póliza' : 'pólizas'}).
            </p>
            <label className="ud-label" htmlFor="dias-enlace">El enlace vence en (días)</label>
            <input id="dias-enlace" type="number" min={1} max={30} value={dias}
                   onChange={(e) => setDias(e.target.value)} className="ud-input mb-3" />
            <label className="ud-label" htmlFor="mensaje-enlace">Mensaje para el corredor (opcional)</label>
            <textarea id="mensaje-enlace" rows={3} maxLength={1000} value={mensaje}
                      onChange={(e) => setMensaje(e.target.value)} className="ud-input mb-4"
                      placeholder="Ej.: Favor cargar la renovación anual de la póliza." />
            {error && <p className="text-sm text-red-600 mb-3">{error}</p>}
            <div className="flex justify-end gap-2">
              <button onClick={onCerrar} disabled={enviando}
                      className="h-9 px-4 rounded-lg border border-gray-200 text-sm text-ud-gris hover:bg-gray-50">
                Cancelar
              </button>
              <button onClick={enviar} disabled={enviando || dias < 1 || dias > 30}
                      className="h-9 px-4 rounded-lg bg-ud-naranja-fuerte text-white text-sm font-semibold hover:opacity-90 disabled:opacity-50 inline-flex items-center gap-2">
                {enviando ? <Loader2 size={14} className="motion-safe:animate-spin" /> : <Send size={14} />}
                Enviar solicitudes
              </button>
            </div>
          </>
        ) : (
          <>
            <p className="flex items-center gap-2 text-sm text-green-700 mt-3">
              <CheckCircle2 size={16} />
              {resultado.enviados.length} {resultado.enviados.length === 1 ? 'solicitud enviada' : 'solicitudes enviadas'}.
            </p>
            {resultado.sin_corredor.length > 0 && (
              <div className="mt-3 rounded-lg bg-amber-50 border border-amber-200 p-3">
                <p className="flex items-center gap-2 text-sm font-semibold text-amber-800">
                  <AlertTriangle size={15} /> Sin corredor con correo ({resultado.sin_corredor.length})
                </p>
                <p className="text-xs text-amber-700 mt-1">
                  Asigne un corredor o pida el documento desde el detalle de cada póliza:
                </p>
                <p className="text-xs font-mono text-amber-900 mt-1 break-words">
                  {resultado.sin_corredor.map((x) => x.numero_poliza).join(', ')}
                </p>
              </div>
            )}
            <div className="flex justify-end mt-5">
              <button onClick={onCerrar} className="h-9 px-4 rounded-lg bg-ud-gris-900 text-white text-sm font-semibold">
                Cerrar
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

export default function BarraSeleccion({ ids, puedePedirDocumento, onLimpiar }) {
  const [exportando, setExportando] = useState(false);
  const [errorExportar, setErrorExportar] = useState(null);
  const [pidiendo, setPidiendo] = useState(false);

  if (ids.length === 0) return null;

  const exportar = async () => {
    setExportando(true);
    setErrorExportar(null);
    try {
      await reportesApi.excelSeleccion(ids);
    } catch (e) {
      setErrorExportar(e.mensajeUsuario ?? 'No se pudo exportar.');
    } finally {
      setExportando(false);
    }
  };

  return (
    <>
      <div className="flex flex-wrap items-center gap-2 px-5 py-2.5 bg-ud-naranja-50 border-b border-ud-naranja/20" role="region" aria-label="Acciones sobre la selección">
        <span className="text-sm font-semibold text-ud-gris tabular-nums">
          {ids.length} {ids.length === 1 ? 'seleccionada' : 'seleccionadas'}
        </span>
        <div className="flex flex-wrap items-center gap-2 ml-auto">
          <button onClick={exportar} disabled={exportando}
                  className="h-8 px-3 rounded-lg bg-white border border-gray-200 text-sm text-ud-gris hover:bg-gray-50 inline-flex items-center gap-1.5 disabled:opacity-50">
            {exportando ? <Loader2 size={14} className="motion-safe:animate-spin" /> : <Download size={14} />}
            Exportar a Excel
          </button>
          {puedePedirDocumento && (
            <button onClick={() => setPidiendo(true)}
                    className="h-8 px-3 rounded-lg bg-white border border-gray-200 text-sm text-ud-gris hover:bg-gray-50 inline-flex items-center gap-1.5">
              <Send size={14} /> Pedir documento a corredores
            </button>
          )}
          <button onClick={onLimpiar} className="h-8 px-2 rounded-lg text-sm text-ud-gris-claro hover:text-ud-gris inline-flex items-center gap-1">
            <X size={14} /> Quitar selección
          </button>
        </div>
        {errorExportar && <p className="w-full text-xs text-red-600">{errorExportar}</p>}
      </div>
      {pidiendo && <VentanaPedirDocumento ids={ids} onCerrar={() => setPidiendo(false)} />}
    </>
  );
}
