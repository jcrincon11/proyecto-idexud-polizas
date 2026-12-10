/**
 * Enlace seguro para el corredor (X-07): un enlace firmado, de un solo uso y
 * con vencimiento, para que el corredor suba la póliza renovada sin cuenta en
 * el sistema. El servidor solo guarda el hash del token.
 */
import { useState } from 'react';
import { toast } from 'sonner';
import { Copy, Send } from 'lucide-react';
import { Modal, BotonCarga } from '../ui/Estados';
import { polizasApi } from '../../services/api';
import { fecha } from '../../utils/formato';

export default function EnlaceCorredorModal({ poliza, onCerrar }) {
  const [dias, setDias] = useState(7);
  const [mensaje, setMensaje] = useState('');
  const [enviarCorreo, setEnviarCorreo] = useState(!!poliza.corredor?.email_principal);
  const [resultado, setResultado] = useState(null);
  const [cargando, setCargando] = useState(false);

  const crear = async (e) => {
    e.preventDefault();
    setCargando(true);
    try {
      const { data } = await polizasApi.crearEnlaceCorredor(poliza.id, {
        dias_vigencia: Number(dias), mensaje: mensaje || null, enviar_correo: enviarCorreo,
      });
      setResultado(data);
    } catch (err) {
      toast.error(err.mensajeUsuario);
    } finally {
      setCargando(false);
    }
  };

  const copiar = () => {
    navigator.clipboard.writeText(resultado.url);
    toast.success('Enlace copiado.');
  };

  return (
    <Modal
      titulo="Solicitar documento al corredor"
      subtitulo="El corredor recibe un enlace personal para cargar el PDF, sin usuario ni contraseña."
      onCerrar={onCerrar}
    >
      {!resultado ? (
        <form onSubmit={crear} className="space-y-3">
          <p className="text-sm text-gray-600">
            Corredor: <b>{poliza.corredor?.nombre_corredor ?? poliza.corredor?.empresa ?? 'sin asignar'}</b>
            {poliza.corredor?.email_principal && <span className="text-gray-400"> ({poliza.corredor.email_principal})</span>}
          </p>
          <label className="block">
            <span className="ud-label">Vigencia del enlace (días)</span>
            <input type="number" min="1" max="30" className="ud-input !w-28" value={dias} onChange={(e) => setDias(e.target.value)} />
          </label>
          <label className="block">
            <span className="ud-label">Mensaje para el corredor (opcional)</span>
            <textarea rows={3} className="ud-input" value={mensaje} onChange={(e) => setMensaje(e.target.value)}
                      placeholder="Ej.: Favor cargar la renovación con vigencia hasta el 31/12/2027." />
          </label>
          <label className="flex items-center gap-2 text-sm text-gray-700">
            <input type="checkbox" checked={enviarCorreo} disabled={!poliza.corredor?.email_principal}
                   onChange={(e) => setEnviarCorreo(e.target.checked)} />
            Enviar el enlace por correo al corredor
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={onCerrar}>Cancelar</button>
            <BotonCarga cargando={cargando} type="submit">{!cargando && <Send size={14} />} Generar enlace</BotonCarga>
          </div>
        </form>
      ) : (
        <div className="space-y-3">
          <p className="text-sm text-green-700 bg-green-50 rounded-lg p-3">
            Enlace creado. Vence el {fecha(resultado.expira)} y sirve una sola vez.
            {resultado.correo && <><br />Correo: {resultado.correo}</>}
          </p>
          <div className="flex gap-2">
            <input readOnly className="ud-input font-mono text-xs" value={resultado.url} onFocus={(e) => e.target.select()} />
            <button className="btn-secondary" onClick={copiar}><Copy size={14} /></button>
          </div>
          <p className="text-xs text-gray-500">
            Cuando el corredor cargue el archivo, aparecerá en la pestaña Documentos y Jurídica recibirá una notificación.
          </p>
          <div className="flex justify-end"><button className="btn-primary" onClick={onCerrar}>Listo</button></div>
        </div>
      )}
    </Modal>
  );
}
