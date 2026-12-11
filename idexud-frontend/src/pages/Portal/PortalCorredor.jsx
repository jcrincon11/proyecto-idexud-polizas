/**
 * Portal público del corredor (X-07). No exige sesión: el token del enlace
 * (personal, de un solo uso y con vencimiento) es la credencial.
 */
import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { Upload, CheckCircle2, AlertTriangle, Loader2, ShieldCheck } from 'lucide-react';
import { portalApi } from '../../services/api';
import { fecha, tamanoArchivo } from '../../utils/formato';

export default function PortalCorredor() {
  const { token } = useParams();
  const [info, setInfo] = useState(null);
  const [error, setError] = useState(null);
  const [archivo, setArchivo] = useState(null);
  const [enviando, setEnviando] = useState(false);
  const [listo, setListo] = useState(null);

  useEffect(() => {
    portalApi.ver(token)
      .then(({ data }) => setInfo(data))
      .catch((e) => setError(e.response?.data?.detail ?? 'El enlace no es válido.'));
  }, [token]);

  const enviar = async (e) => {
    e.preventDefault();
    if (!archivo) return;
    if (info?.max_mb && archivo.size > info.max_mb * 1024 * 1024) {
      setError(`El archivo supera el máximo de ${info.max_mb} MB.`);
      return;
    }
    setEnviando(true);
    setError(null);
    try {
      const { data } = await portalApi.subir(token, archivo);
      setListo(data);
    } catch (err) {
      setError(err.response?.data?.detail ?? 'No se pudo cargar el archivo. Intente de nuevo.');
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col items-center justify-center p-6">
      <div className="w-full max-w-md">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-10 h-10 rounded bg-ud-naranja-fuerte flex items-center justify-center text-white font-bold">IX</div>
          <div>
            <p className="font-bold text-gray-900 leading-tight">IDEXUD</p>
            <p className="text-xs text-gray-500">Universidad Distrital Francisco José de Caldas</p>
          </div>
        </div>

        <div className="bg-white rounded-2xl shadow-ud-card border border-gray-100 p-6">
          {!info && !error && (
            <div className="flex items-center gap-2 text-sm text-gray-500"><Loader2 size={16} className="motion-safe:animate-spin" /> Verificando enlace…</div>
          )}

          {error && !info && (
            <div className="text-center space-y-2">
              <AlertTriangle className="mx-auto text-amber-700" />
              <p className="text-sm font-semibold text-gray-800">{error}</p>
              <p className="text-xs text-gray-500">Si necesita un enlace nuevo, escríbale a su contacto en IDEXUD.</p>
            </div>
          )}

          {listo && (
            <div className="text-center space-y-3">
              <CheckCircle2 className="mx-auto text-green-700" size={36} />
              <p className="font-bold text-gray-900">Documento recibido</p>
              <p className="text-sm text-gray-600">{listo.mensaje}</p>
              <p className="text-[11px] text-gray-500 font-mono break-all">
                <ShieldCheck size={10} className="inline -mt-0.5 mr-1" />SHA-256 {listo.sha256}
              </p>
            </div>
          )}

          {info && !listo && (
            <form onSubmit={enviar} className="space-y-4">
              <div>
                <h1 className="text-lg font-bold text-gray-900">Cargar documento de póliza</h1>
                <p className="text-sm text-gray-600 mt-1">
                  Póliza <b>{info.numero_poliza}</b> · {info.tipo.replace(/_/g, ' ').toLowerCase()} · vence {fecha(info.vigencia_hasta)}
                </p>
                {info.mensaje && <p className="text-sm text-gray-700 bg-gray-50 rounded-lg p-3 mt-3 italic">{info.mensaje}</p>}
              </div>
              <label className="flex flex-col items-center gap-2 border-2 border-dashed border-gray-200 rounded-xl p-8 text-center cursor-pointer hover:border-ud-naranja">
                <Upload className="text-gray-500" />
                <span className="text-sm text-gray-600">{archivo ? archivo.name : 'Seleccione el PDF de la póliza'}</span>
                {archivo && <span className="text-xs text-gray-500">{tamanoArchivo(archivo.size)}</span>}
                <span className="text-[11px] text-gray-500">PDF, JPG o PNG · máximo {info.max_mb} MB</span>
                <input type="file" accept=".pdf,image/png,image/jpeg" className="hidden" onChange={(e) => setArchivo(e.target.files?.[0] ?? null)} />
              </label>
              {error && <p className="text-sm text-red-700">{error}</p>}
              <button type="submit" disabled={!archivo || enviando} className="btn-primary w-full justify-center">
                {enviando && <Loader2 size={15} className="motion-safe:animate-spin" />} Enviar a IDEXUD
              </button>
              <p className="text-[11px] text-gray-500 text-center">
                Enlace personal de un solo uso. Vence el {fecha(info.expira)}.
              </p>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
