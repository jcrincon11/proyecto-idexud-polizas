/**
 * Línea de tiempo de la póliza (N-03): cambios auditados, documentos y
 * alertas enviadas, en orden cronológico inverso.
 */
import { useEffect, useState } from 'react';
import { Pencil, Plus, Trash2, FileUp, Mail, FileArchive, Circle } from 'lucide-react';
import { Cargando, ErrorCaja, Vacio } from '../ui/Estados';
import { polizasApi } from '../../services/api';
import { fechaHora } from '../../utils/formato';
import { Cambios } from '../../pages/Auditoria/AuditoriaPage';

function icono(ev) {
  if (ev.origen === 'alerta') return { Icono: Mail, clase: 'bg-amber-100 text-amber-700' };
  if (ev.accion === 'SUBIR_DOCUMENTO' || ev.entidad === 'documento') return { Icono: FileUp, clase: 'bg-green-100 text-green-700' };
  if (ev.accion === 'CREAR') return { Icono: Plus, clase: 'bg-blue-100 text-blue-700' };
  if (ev.accion === 'ELIMINAR') return { Icono: Trash2, clase: 'bg-red-100 text-red-700' };
  if (ev.accion === 'GENERAR_EXPEDIENTE') return { Icono: FileArchive, clase: 'bg-purple-100 text-purple-700' };
  if (ev.accion === 'ACTUALIZAR') return { Icono: Pencil, clase: 'bg-gray-100 text-gray-600' };
  return { Icono: Circle, clase: 'bg-gray-100 text-gray-500' };
}

export default function HistorialTab({ polizaId }) {
  const [eventos, setEventos] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    polizasApi.historial(polizaId).then(({ data }) => setEventos(data)).catch((e) => setError(e.mensajeUsuario));
  }, [polizaId]);

  if (error) return <div className="ud-card"><ErrorCaja mensaje={error} /></div>;
  if (!eventos) return <div className="ud-card"><Cargando /></div>;
  if (!eventos.length) return <div className="ud-card"><Vacio titulo="Sin eventos registrados" /></div>;

  return (
    <div className="ud-card p-6">
      <ol className="relative border-l border-gray-200 ml-4 space-y-6">
        {eventos.map((ev) => {
          const { Icono, clase } = icono(ev);
          return (
            <li key={ev.id} className="ml-6">
              <span className={`absolute -left-4 w-8 h-8 rounded-full flex items-center justify-center ring-4 ring-white ${clase}`}>
                <Icono size={14} />
              </span>
              <p className="text-sm text-gray-800">{ev.descripcion}</p>
              <p className="text-xs text-gray-500">
                {fechaHora(ev.fecha)} · {ev.usuario}{ev.entidad && ev.entidad !== 'poliza' ? ` · ${ev.entidad}` : ''}
              </p>
              <Cambios cambios={ev.cambios} />
            </li>
          );
        })}
      </ol>
    </div>
  );
}
