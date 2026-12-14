/**
 * Configuración (N-06): umbrales de alerta, destinatarios por área, reglas de
 * cobertura y pesos del índice de riesgo. Solo ADMIN guarda; los demás roles
 * ven los valores vigentes. Cada cambio queda en la auditoría.
 */
import { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Save, RotateCcw, Check, X, Plus, Trash2 } from 'lucide-react';
import DashboardHeader from '../../components/layout/DashboardHeader';
import { Cargando, ErrorCaja, BotonCarga } from '../../components/ui/Estados';
import { configuracionApi, siexudApi } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { fechaHora, ETIQUETA_TIPO_POLIZA } from '../../utils/formato';

const TITULOS = {
  umbrales_alerta: 'Días de aviso antes del vencimiento',
  dias_por_vencer: 'Días para marcar «por vencer»',
  dias_alerta_cartera: 'Días sin reintegro para alertar a Financiera',
  destinatarios: 'Destinatarios por tipo de alerta',
  notificar_supervisor: 'Avisar al supervisor del proyecto',
  notificar_corredor: 'Avisar al corredor',
  resumen_semanal: 'Resumen semanal los lunes',
  informe_mensual: 'Informe PDF el día 1 de cada mes',
  requisitos_cobertura_defecto: 'Amparos exigidos por defecto',
  pesos_riesgo: 'Pesos del índice de riesgo',
};

const GRUPOS_CORREO = { vencimiento: 'Vencimientos', cartera: 'Cartera (Financiera)', resumen: 'Resumen semanal', informe: 'Informe mensual (PDF)' };

function Editor({ clave, valor, onChange, deshabilitado }) {
  if (typeof valor === 'boolean') {
    return (
      <button type="button" disabled={deshabilitado} onClick={() => onChange(!valor)}
              className={`relative w-11 h-6 rounded-full transition-colors ${valor ? 'bg-ud-naranja' : 'bg-gray-300'} disabled:opacity-60`}
              aria-pressed={valor}>
        <span className={`absolute top-0.5 w-5 h-5 rounded-full bg-white shadow transition ${valor ? 'left-[22px]' : 'left-0.5'}`} />
      </button>
    );
  }
  if (typeof valor === 'number') {
    return <input type="number" min="0" max="365" disabled={deshabilitado} className="ud-input !w-28" value={valor}
                  onChange={(e) => onChange(e.target.value === '' ? 0 : parseInt(e.target.value, 10))} />;
  }
  if (clave === 'umbrales_alerta') {
    return (
      <input disabled={deshabilitado} className="ud-input !w-64" defaultValue={valor.join(', ')}
             onBlur={(e) => onChange(e.target.value.split(',').map((x) => parseInt(x.trim(), 10)).filter((n) => !Number.isNaN(n)))}
             placeholder="90, 30, 15, 7, 3, 1" />
    );
  }
  if (clave === 'destinatarios') {
    return (
      <div className="space-y-2 w-full">
        {Object.entries(GRUPOS_CORREO).map(([g, label]) => (
          <label key={g} className="block">
            <span className="text-xs text-gray-500">{label}</span>
            <input disabled={deshabilitado} className="ud-input" defaultValue={(valor[g] ?? []).join(', ')}
                   placeholder="correo@udistrital.edu.co, otro@udistrital.edu.co"
                   onBlur={(e) => onChange({ ...valor, [g]: e.target.value.split(',').map((c) => c.trim()).filter(Boolean) })} />
          </label>
        ))}
      </div>
    );
  }
  if (clave === 'pesos_riesgo') {
    return (
      <div className="flex flex-wrap gap-3">
        {Object.entries(valor).map(([k, v]) => (
          <label key={k} className="block">
            <span className="text-xs text-gray-500 capitalize">{k}</span>
            <input type="number" min="0" max="100" disabled={deshabilitado} className="ud-input !w-20" value={v}
                   onChange={(e) => onChange({ ...valor, [k]: Number(e.target.value) })} />
          </label>
        ))}
      </div>
    );
  }
  if (clave === 'requisitos_cobertura_defecto') {
    const actualizar = (i, campo, v) => onChange(valor.map((r, j) => (j === i ? { ...r, [campo]: v } : r)));
    return (
      <div className="space-y-2 w-full">
        {valor.map((r, i) => (
          <div key={i} className="flex flex-wrap items-center gap-2">
            <select disabled={deshabilitado} className="ud-input !w-56" value={r.tipo} onChange={(e) => actualizar(i, 'tipo', e.target.value)}>
              {Object.entries(ETIQUETA_TIPO_POLIZA).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
            </select>
            <input type="number" min="1" max="100" disabled={deshabilitado} className="ud-input !w-20" value={r.porcentaje_valor}
                   onChange={(e) => actualizar(i, 'porcentaje_valor', Number(e.target.value))} />
            <span className="text-xs text-gray-500">% del valor +</span>
            <input type="number" min="0" max="120" disabled={deshabilitado} className="ud-input !w-20" value={r.meses_posteriores}
                   onChange={(e) => actualizar(i, 'meses_posteriores', Number(e.target.value))} />
            <span className="text-xs text-gray-500">meses</span>
            {!deshabilitado && (
              <button type="button" className="p-1.5 text-gray-500 hover:text-red-600" onClick={() => onChange(valor.filter((_, j) => j !== i))}>
                <Trash2 size={14} />
              </button>
            )}
          </div>
        ))}
        {!deshabilitado && (
          <button type="button" className="text-xs font-semibold text-ud-naranja-fuerte flex items-center gap-1"
                  onClick={() => onChange([...valor, { tipo: 'CUMPLIMIENTO', porcentaje_valor: 10, meses_posteriores: 6 }])}>
            <Plus size={13} /> Agregar amparo
          </button>
        )}
      </div>
    );
  }
  return <pre className="text-xs bg-gray-50 p-2 rounded">{JSON.stringify(valor, null, 2)}</pre>;
}

function Parametro({ p, esAdmin, onGuardado }) {
  const [valor, setValor] = useState(p.valor);
  const [guardando, setGuardando] = useState(false);
  const cambiado = JSON.stringify(valor) !== JSON.stringify(p.valor);

  const guardar = async (v = valor) => {
    setGuardando(true);
    try {
      await configuracionApi.guardar(p.clave, v);
      toast.success('Parámetro guardado.');
      onGuardado();
    } catch (e) {
      toast.error(e.mensajeUsuario);
    } finally {
      setGuardando(false);
    }
  };

  return (
    <div className="flex flex-col md:flex-row gap-4 py-4 border-b border-gray-50 last:border-0">
      <div className="md:w-1/3">
        <p className="text-sm font-semibold text-gray-800">{TITULOS[p.clave] ?? p.clave}</p>
        <p className="text-xs text-gray-500 mt-0.5">{p.descripcion}</p>
        {p.modificado_por && (
          <p className="text-[11px] text-gray-500 mt-1">Cambiado por {p.modificado_por} · {fechaHora(p.updated_at)}</p>
        )}
      </div>
      <div className="flex-1 flex flex-wrap items-start gap-3">
        <Editor clave={p.clave} valor={valor} onChange={setValor} deshabilitado={!esAdmin} />
        {esAdmin && cambiado && (
          <BotonCarga className="btn-primary !py-2" cargando={guardando} onClick={() => guardar()}>
            {!guardando && <Save size={14} />} Guardar
          </BotonCarga>
        )}
        {esAdmin && JSON.stringify(p.valor) !== JSON.stringify(p.por_defecto) && !cambiado && (
          <button className="btn-secondary !py-2 text-xs" onClick={() => { setValor(p.por_defecto); guardar(p.por_defecto); }}>
            <RotateCcw size={13} /> Valor por defecto
          </button>
        )}
      </div>
    </div>
  );
}

function Funcion({ activo, titulo, detalle }) {
  return (
    <div className="flex items-start gap-3">
      <span className={`mt-0.5 w-5 h-5 rounded-full flex items-center justify-center ${activo ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-500'}`}>
        {activo ? <Check size={12} /> : <X size={12} />}
      </span>
      <div>
        <p className="text-sm font-semibold text-gray-800">{titulo}</p>
        <p className="text-xs text-gray-500">{detalle}</p>
      </div>
    </div>
  );
}

export default function ConfiguracionPage() {
  const { esAdmin, funciones, usuario } = useAuth();
  const [parametros, setParametros] = useState(null);
  const [error, setError] = useState(null);
  const [sincronizando, setSincronizando] = useState(false);

  const cargar = useCallback(() => {
    configuracionApi.listar().then(({ data }) => setParametros(data)).catch((e) => setError(e.mensajeUsuario));
  }, []);
  useEffect(cargar, [cargar]);

  const sincronizar = async () => {
    setSincronizando(true);
    try {
      await siexudApi.sincronizar();
      toast.success('Proyectos SIEXUD sincronizados.');
    } catch (e) {
      toast.error(e.mensajeUsuario);
    } finally {
      setSincronizando(false);
    }
  };

  return (
    <div className="animate-fade-in">
      <DashboardHeader
        breadcrumb="IDEXUD · Sistema"
        title="Configuración"
        subtitle={esAdmin ? 'Los cambios aplican desde la siguiente ejecución del motor de alertas.' : 'Solo un administrador puede cambiar estos valores.'}
      />
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-2 ud-card px-5">
          {error && <ErrorCaja mensaje={error} onReintentar={cargar} />}
          {!error && !parametros && <Cargando />}
          {parametros?.map((p) => (
            <Parametro key={`${p.clave}-${p.updated_at}`} p={p} esAdmin={esAdmin} onGuardado={cargar} />
          ))}
        </div>
        <div className="space-y-6">
          <div className="ud-card p-5 space-y-4">
            <h2 className="font-bold text-gray-800">Estado de integraciones</h2>
            <Funcion activo={funciones.auth_mode === 'keycloak'} titulo="Inicio de sesión institucional (Keycloak)"
                     detalle={funciones.auth_mode === 'keycloak' ? 'Tokens validados contra el realm.' : 'Modo demostración: el rol se elige en la barra superior.'} />
            <Funcion activo={funciones.correo_real} titulo="Envío real de correos (SMTP)"
                     detalle={funciones.correo_real ? 'Las alertas salen por el servidor de correo.' : 'Los correos se guardan en uploads/bandeja_salida para revisión.'} />
            <Funcion activo={funciones.ia} titulo="Inteligencia artificial (lectura de PDF y asistente)"
                     detalle={funciones.ia ? `Proveedores en orden: ${(funciones.ia_proveedores ?? []).join(' → ')}.` : 'Configure GEMINI_API_KEY u Ollama en el servidor para activarla.'} />
          </div>
          <div className="ud-card p-5">
            <h2 className="font-bold text-gray-800">SIEXUD</h2>
            <p className="text-xs text-gray-500 mb-3">Se sincroniza todos los días a las 2:00 a. m. También puede hacerlo ahora.</p>
            <BotonCarga className="btn-secondary" cargando={sincronizando} onClick={sincronizar}>Sincronizar proyectos</BotonCarga>
          </div>
          <div className="ud-card p-5 text-xs text-gray-500">
            <p className="font-bold text-gray-700 text-sm mb-1">Su sesión</p>
            <p>{usuario.nombre}</p>
            <p>{usuario.email}</p>
            <p>Roles: {usuario.roles?.join(', ') || '—'}</p>
          </div>
        </div>
      </div>
    </div>
  );
}
