/**
 * Gestión documental de la póliza (N-04 / E-14).
 * Subida de PDF o imagen con validación en el servidor (tipo real por firma
 * del archivo, tamaño máximo), nombre interno con UUID y hash SHA-256.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { toast } from 'sonner';
import { Upload, FileText, Eye, Download, Trash2, ShieldCheck } from 'lucide-react';
import { Cargando, ErrorCaja, Vacio, BotonCarga } from '../ui/Estados';
import { documentosApi } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { fechaHora, tamanoArchivo } from '../../utils/formato';

export const TIPOS_DOCUMENTO = {
  POLIZA: 'Póliza',
  ANEXO: 'Anexo',
  RECIBO_PAGO: 'Recibo de pago',
  SOPORTE_SINIESTRO: 'Soporte de siniestro',
  OTRO: 'Otro',
};

export default function DocumentosTab({ polizaId }) {
  const { tieneRol } = useAuth();
  const [docs, setDocs] = useState(null);
  const [error, setError] = useState(null);
  const [archivo, setArchivo] = useState(null);
  const [tipo, setTipo] = useState('POLIZA');
  const [descripcion, setDescripcion] = useState('');
  const [subiendo, setSubiendo] = useState(false);
  const [arrastrando, setArrastrando] = useState(false);
  const input = useRef(null);
  const puedeSubir = tieneRol('PMO', 'JURIDICA', 'FINANCIERA');
  const puedeBorrar = tieneRol('JURIDICA');

  const cargar = useCallback(() => {
    documentosApi.listar(polizaId).then(({ data }) => setDocs(data)).catch((e) => setError(e.mensajeUsuario));
  }, [polizaId]);
  useEffect(cargar, [cargar]);

  const subir = async (e) => {
    e.preventDefault();
    if (!archivo) return;
    setSubiendo(true);
    try {
      await documentosApi.subir(polizaId, archivo, tipo, descripcion);
      toast.success('Documento cargado.');
      setArchivo(null);
      setDescripcion('');
      if (input.current) input.current.value = '';
      cargar();
    } catch (err) {
      toast.error(err.mensajeUsuario);
    } finally {
      setSubiendo(false);
    }
  };

  const accion = async (fn, ok) => {
    try {
      await fn();
      if (ok) toast.success(ok);
    } catch (err) {
      toast.error(err.mensajeUsuario);
    }
  };

  const eliminar = (d) => {
    if (!window.confirm(`¿Eliminar «${d.nombre_original}»? Esta acción queda en la auditoría.`)) return;
    accion(() => documentosApi.eliminar(d.id), 'Documento eliminado.').then(cargar);
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div className="lg:col-span-2 ud-card overflow-hidden">
        {error && <ErrorCaja mensaje={error} onReintentar={cargar} />}
        {!error && !docs && <Cargando />}
        {docs && docs.length === 0 && (
          <Vacio icono={FileText} titulo="Sin documentos" texto="Cargue el PDF de la póliza, sus anexos y los recibos de pago para tener el expediente completo." />
        )}
        {docs && docs.length > 0 && (
          <ul className="divide-y divide-gray-50">
            {docs.map((d) => (
              <li key={d.id} className="flex items-center gap-3 px-4 py-3">
                <span className="w-9 h-9 rounded-lg bg-red-50 text-red-600 flex items-center justify-center flex-shrink-0">
                  <FileText size={17} />
                </span>
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-semibold text-gray-800 truncate">{d.nombre_original}</p>
                  <p className="text-xs text-gray-500">
                    {TIPOS_DOCUMENTO[d.tipo] ?? d.tipo} · {tamanoArchivo(d.tamano_bytes)} · {d.subido_por} · {fechaHora(d.created_at)}
                  </p>
                  {d.descripcion && <p className="text-xs text-gray-400 truncate">{d.descripcion}</p>}
                  <p className="text-[10px] text-gray-400 font-mono truncate" title="Huella SHA-256: prueba de que el archivo no ha cambiado">
                    <ShieldCheck size={10} className="inline -mt-0.5 mr-1" />{d.sha256}
                  </p>
                </div>
                <button title="Ver" className="p-2 text-gray-400 hover:text-gray-800" onClick={() => accion(() => documentosApi.ver(d.id))}>
                  <Eye size={16} />
                </button>
                <button title="Descargar" className="p-2 text-gray-400 hover:text-gray-800"
                        onClick={() => accion(() => documentosApi.descargar(d.id, d.nombre_original))}>
                  <Download size={16} />
                </button>
                {puedeBorrar && (
                  <button title="Eliminar" className="p-2 text-gray-400 hover:text-red-600" onClick={() => eliminar(d)}>
                    <Trash2 size={16} />
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>

      {puedeSubir && (
        <form onSubmit={subir} className="ud-card p-5 space-y-3 h-fit">
          <h3 className="font-bold text-sm text-gray-800">Cargar documento</h3>
          <label
            onDragOver={(e) => { e.preventDefault(); setArrastrando(true); }}
            onDragLeave={() => setArrastrando(false)}
            onDrop={(e) => { e.preventDefault(); setArrastrando(false); setArchivo(e.dataTransfer.files?.[0] ?? null); }}
            className={`flex flex-col items-center justify-center gap-2 border-2 border-dashed rounded-xl p-6 text-center cursor-pointer transition-colors ${
              arrastrando ? 'border-ud-naranja bg-ud-naranja-50' : 'border-gray-200 hover:border-gray-300'}`}
          >
            <Upload size={22} className="text-gray-400" />
            <span className="text-xs text-gray-600">{archivo ? archivo.name : 'Arrastre un PDF o imagen, o haga clic'}</span>
            {archivo && <span className="text-[11px] text-gray-400">{tamanoArchivo(archivo.size)}</span>}
            <input ref={input} type="file" accept=".pdf,image/png,image/jpeg" className="hidden"
                   onChange={(e) => setArchivo(e.target.files?.[0] ?? null)} />
          </label>
          <label className="block">
            <span className="ud-label">Tipo</span>
            <select className="ud-input" value={tipo} onChange={(e) => setTipo(e.target.value)}>
              {Object.entries(TIPOS_DOCUMENTO).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
          <label className="block">
            <span className="ud-label">Descripción (opcional)</span>
            <input className="ud-input" value={descripcion} onChange={(e) => setDescripcion(e.target.value)} />
          </label>
          <BotonCarga className="btn-primary w-full justify-center" cargando={subiendo} disabled={!archivo} type="submit">
            {!subiendo && <Upload size={14} />} Cargar
          </BotonCarga>
        </form>
      )}
    </div>
  );
}
