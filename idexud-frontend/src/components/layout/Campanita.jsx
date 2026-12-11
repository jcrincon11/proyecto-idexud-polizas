/**
 * Campanita de notificaciones (canal SISTEMA del motor de alertas, N-01).
 * Consulta cada 2 minutos las alertas no leídas; clic en una la marca como
 * leída y abre la póliza.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, CheckCheck } from 'lucide-react';
import { alertasApi } from '../../services/api';
import { haceCuanto } from '../../utils/formato';

const COLOR_TIPO = {
  VENCIMIENTO: 'bg-amber-500',
  VENCIDA: 'bg-red-500',
  CARTERA: 'bg-blue-500',
  COBERTURA: 'bg-purple-500',
  DOCUMENTO: 'bg-green-500',
};

export default function Campanita() {
  const [abierto, setAbierto] = useState(false);
  const [noLeidas, setNoLeidas] = useState(0);
  const [items, setItems] = useState([]);
  const navigate = useNavigate();
  const caja = useRef(null);

  const cargar = useCallback(() => {
    alertasApi
      .listar({ canal: 'SISTEMA', leida: false, por_pagina: 8 })
      .then(({ data }) => {
        setItems(data.items ?? []);
        setNoLeidas(data.total ?? 0);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    cargar();
    const t = setInterval(cargar, 120_000);
    return () => clearInterval(t);
  }, [cargar]);

  useEffect(() => {
    if (!abierto) return undefined;
    const fuera = (e) => caja.current && !caja.current.contains(e.target) && setAbierto(false);
    document.addEventListener('mousedown', fuera);
    return () => document.removeEventListener('mousedown', fuera);
  }, [abierto]);

  const abrir = async (alerta) => {
    setAbierto(false);
    try {
      await alertasApi.actualizar(alerta.id, { leida: true });
    } catch { /* no bloquea la navegación */ }
    cargar();
    navigate(`/polizas/${alerta.poliza_id}`);
  };

  const marcarTodas = async () => {
    await alertasApi.marcarLeidas().catch(() => {});
    cargar();
  };

  return (
    <div className="relative" ref={caja}>
      <button
        onClick={() => setAbierto((a) => !a)}
        className="relative p-2 rounded-lg text-gray-500 hover:bg-gray-100"
        aria-label={`Notificaciones (${noLeidas} sin leer)`}
      >
        <Bell size={18} />
        {noLeidas > 0 && (
          <span className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 rounded-full bg-red-600 text-white text-[11px] font-bold flex items-center justify-center">
            {noLeidas > 99 ? '99+' : noLeidas}
          </span>
        )}
      </button>
      {abierto && (
        <div className="absolute right-0 mt-2 w-96 bg-white rounded-xl shadow-2xl border border-gray-100 overflow-hidden z-50">
          <div className="flex items-center justify-between px-4 py-3 border-b border-gray-100">
            <p className="text-sm font-bold text-gray-800">Notificaciones</p>
            {noLeidas > 0 && (
              <button onClick={marcarTodas} className="flex items-center gap-1 text-xs text-ud-naranja-fuerte hover:underline">
                <CheckCheck size={14} /> Marcar todas como leídas
              </button>
            )}
          </div>
          <div className="max-h-96 overflow-y-auto divide-y divide-gray-50">
            {items.length === 0 && <p className="text-sm text-gray-500 p-6 text-center">No hay notificaciones pendientes.</p>}
            {items.map((a) => (
              <button key={a.id} onClick={() => abrir(a)} className="w-full flex gap-3 px-4 py-3 text-left hover:bg-gray-50">
                <span className={`mt-1.5 w-2 h-2 rounded-full flex-shrink-0 ${COLOR_TIPO[a.tipo] ?? 'bg-gray-400'}`} />
                <span className="min-w-0">
                  <span className="block text-sm text-gray-800 leading-snug">{a.asunto}</span>
                  <span className="block text-xs text-gray-500 mt-0.5 truncate">
                    {a.contratista ? `${a.contratista} · ` : ''}{haceCuanto(a.created_at)}
                  </span>
                </span>
              </button>
            ))}
          </div>
          <button
            onClick={() => { setAbierto(false); navigate('/alertas'); }}
            className="w-full py-2.5 text-xs font-semibold text-gray-600 border-t border-gray-100 hover:bg-gray-50"
          >
            Ver todas las alertas
          </button>
        </div>
      )}
    </div>
  );
}
