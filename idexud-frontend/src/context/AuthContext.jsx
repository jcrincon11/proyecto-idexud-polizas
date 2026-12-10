// src/context/AuthContext.jsx
// =============================================================================
// Usuario autenticado y sus roles (N-02).
//
// La fuente de verdad es el backend: GET /me devuelve el usuario que el
// servidor reconoció (JWT de Keycloak o, en modo demo, el rol elegido).
// El frontend solo oculta botones según el rol; la autorización real la
// aplica el backend con require_roles(...) en cada endpoint.
//
// Modo demo (VITE_KEYCLOAK_ENABLED=false + backend AUTH_MODE=dev): un selector
// permite cambiar de rol para mostrar el flujo de cada área. Con Keycloak el
// selector no aparece y el rol sale del token institucional.
// =============================================================================

import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { LogOut } from 'lucide-react';
import { authApi, KEYCLOAK_ENABLED, sesion } from '../services/api';
import { cerrarSesion } from '../auth/KeycloakGuard';

export const ROLES = {
  PMO: { nombre: 'PMO', descripcion: 'Gestión de proyectos', color: '#2563EB' },
  JURIDICA: { nombre: 'Jurídica', descripcion: 'Revisión y expedición', color: '#7C3AED' },
  FINANCIERA: { nombre: 'Financiera', descripcion: 'Pagos, cartera y reintegros', color: '#059669' },
  ADMIN: { nombre: 'Administración', descripcion: 'Acceso completo y configuración', color: '#DC2626' },
  LECTOR: { nombre: 'Consulta', descripcion: 'Solo lectura', color: '#64748B' },
};

// ── Permisos por estado del flujo de solicitudes (espejo del backend) ─────────
export const CAMPOS_EDITABLES_POR_ESTADO = {
  BORRADOR: {
    PMO: ['descripcion', 'tipo_garantia', 'enlace_nextcloud', 'monto_asegurado'],
    JURIDICA: [],
    FINANCIERA: [],
    ADMIN: ['*'],
  },
  SOLICITUD_PMO: { PMO: ['observaciones_pmo'], JURIDICA: [], FINANCIERA: [], ADMIN: ['*'] },
  JURIDICA_ANALISIS: {
    PMO: ['centro_de_costos'],
    JURIDICA: ['centro_de_costos', 'aseguradora', 'numero_poliza_borrador',
      'fecha_inicio_vigencia', 'fecha_fin_vigencia', 'condiciones_especiales'],
    FINANCIERA: [],
    ADMIN: ['*'],
  },
  EMITIDA: {
    PMO: [],
    JURIDICA: ['numero_poliza', 'fecha_emision', 'enlace_documento_poliza'],
    FINANCIERA: ['valor_prima', 'fecha_pago_programado'],
    ADMIN: ['*'],
  },
  PAGADA: {
    PMO: [],
    JURIDICA: [],
    FINANCIERA: ['valor_prima_pagada', 'fecha_pago_real', 'comprobante_pago', 'valor_reintegro'],
    ADMIN: ['*'],
  },
  REINTEGRADA: { PMO: [], JURIDICA: [], FINANCIERA: ['observaciones_reintegro'], ADMIN: ['*'] },
  NO_REQUIERE_REINTEGRO: { PMO: [], JURIDICA: [], FINANCIERA: ['observaciones_reintegro'], ADMIN: ['*'] },
};

export const puedeEditarCampo = (campo, estado, rol) => {
  const permisos = CAMPOS_EDITABLES_POR_ESTADO[estado]?.[rol] ?? [];
  return permisos.includes('*') || permisos.includes(campo);
};

export const puedeEditarAlgo = (estado, rol) =>
  (CAMPOS_EDITABLES_POR_ESTADO[estado]?.[rol] ?? []).length > 0;

export const LABEL_ESTADO = {
  BORRADOR: 'Borrador',
  SOLICITUD_PMO: 'Revisión PMO',
  JURIDICA_ANALISIS: 'Análisis Jurídico',
  EMITIDA: 'Emitida',
  PAGADA: 'Pagada',
  REINTEGRADA: 'Reintegrada',
  NO_REQUIERE_REINTEGRO: 'Sin Reintegro',
};

export const COLOR_ESTADO = {
  BORRADOR: { bg: '#F1F5F9', text: '#475569', border: '#CBD5E1' },
  SOLICITUD_PMO: { bg: '#DBEAFE', text: '#1D4ED8', border: '#93C5FD' },
  JURIDICA_ANALISIS: { bg: '#EDE9FE', text: '#6D28D9', border: '#C4B5FD' },
  EMITIDA: { bg: '#D1FAE5', text: '#065F46', border: '#6EE7B7' },
  PAGADA: { bg: '#FEF3C7', text: '#92400E', border: '#FCD34D' },
  REINTEGRADA: { bg: '#ECFDF5', text: '#047857', border: '#A7F3D0' },
  NO_REQUIERE_REINTEGRO: { bg: '#F0FDF4', text: '#166534', border: '#86EFAC' },
};

function iniciales(nombre = '') {
  return nombre
    .replace(/\(.*?\)/g, '')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join('') || 'U';
}

function armarUsuario(datos) {
  const info = ROLES[datos.rol] ?? ROLES.LECTOR;
  return {
    ...datos,
    iniciales: iniciales(datos.nombre),
    color: info.color,
    descripcion: info.descripcion,
  };
}

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [usuario, setUsuario] = useState(null);
  const [funciones, setFunciones] = useState({});
  const [error, setError] = useState(null);
  const [selectorVisible, setSelectorVisible] = useState(false);
  const [version, setVersion] = useState(0);

  const cargar = useCallback(async () => {
    try {
      const { data } = await authApi.yo();
      setUsuario(armarUsuario(data));
      setFunciones(data.funciones ?? {});
      setError(null);
    } catch (e) {
      setError(e.mensajeUsuario ?? 'No se pudo validar la sesión.');
    }
  }, []);

  useEffect(() => {
    cargar();
  }, [cargar]);

  const cambiarRol = useCallback(async (rol) => {
    sesion.guardarRolDev(rol);
    setSelectorVisible(false);
    await cargar();
    setVersion((v) => v + 1); // vuelve a montar las páginas con los permisos nuevos
  }, [cargar]);

  const tieneRol = useCallback(
    (...roles) => !!usuario && (usuario.roles?.includes('ADMIN') || roles.some((r) => usuario.roles?.includes(r))),
    [usuario],
  );

  if (error && !usuario) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-3 bg-gray-50 p-6 text-center">
        <p className="text-sm font-semibold text-red-700">{error}</p>
        <p className="text-xs text-gray-500 max-w-sm">
          Verifique que el backend esté encendido y que su sesión institucional siga activa.
        </p>
        <button className="btn-primary" onClick={cargar}>Reintentar</button>
      </div>
    );
  }

  if (!usuario) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="w-10 h-10 border-4 border-ud-naranja border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  const modoDemo = !KEYCLOAK_ENABLED && usuario.origen === 'dev';

  return (
    <AuthContext.Provider
      value={{
        usuario,
        funciones,
        modoDemo,
        cambiarRol,
        selectorVisible,
        setSelectorVisible,
        tieneRol,
        esAdmin: usuario.rol === 'ADMIN',
        puedeEditar: (campo, estado) => puedeEditarCampo(campo, estado, usuario.rol),
        puedeEditarAlgo: (estado) => puedeEditarAlgo(estado, usuario.rol),
      }}
    >
      <div key={version} className="contents">{children}</div>

      {selectorVisible && modoDemo && (
        <div
          className="fixed inset-0 z-[9999] flex items-center justify-center bg-black/50 backdrop-blur-sm"
          onClick={() => setSelectorVisible(false)}
        >
          <div className="bg-white rounded-2xl p-8 w-[420px] shadow-2xl" onClick={(e) => e.stopPropagation()}>
            <p className="text-[11px] font-semibold tracking-widest text-gray-400 uppercase mb-2">
              Modo demostración
            </p>
            <h2 className="text-xl font-bold text-gray-900 mb-1">Ver el sistema como…</h2>
            <p className="text-xs text-gray-500 mb-5">
              El servidor aplica los permisos del rol elegido. Con el inicio de sesión
              institucional (Keycloak) el rol sale del token y este selector desaparece.
            </p>
            <div className="flex flex-col gap-2">
              {['PMO', 'JURIDICA', 'FINANCIERA', 'ADMIN'].map((rol) => {
                const info = ROLES[rol];
                const activo = usuario.rol === rol;
                return (
                  <button
                    key={rol}
                    onClick={() => cambiarRol(rol)}
                    className="flex items-center gap-3 px-4 py-3 rounded-xl border-2 text-left transition-colors"
                    style={{
                      borderColor: activo ? info.color : '#E2E8F0',
                      background: activo ? `${info.color}10` : '#fff',
                    }}
                  >
                    <span
                      className="w-9 h-9 rounded-full text-white text-xs font-bold flex items-center justify-center"
                      style={{ background: info.color }}
                    >
                      {rol.slice(0, 2)}
                    </span>
                    <span>
                      <span className="block font-semibold text-gray-900 text-sm">{info.nombre}</span>
                      <span className="block text-xs text-gray-500">{info.descripcion}</span>
                    </span>
                    {activo && <span className="ml-auto" style={{ color: info.color }}>✓</span>}
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth debe usarse dentro de <AuthProvider>');
  return ctx;
}

/** Insignia del usuario en la barra superior. */
export function UserRolBadge() {
  const { usuario, modoDemo, setSelectorVisible } = useAuth();
  const info = ROLES[usuario.rol] ?? ROLES.LECTOR;

  return (
    <div className="flex items-center gap-2">
      <button
        onClick={() => modoDemo && setSelectorVisible(true)}
        title={modoDemo ? 'Cambiar rol (demo)' : usuario.email}
        className={`flex items-center gap-2.5 pl-1.5 pr-3 py-1.5 rounded-full border border-gray-200 bg-gray-50 ${
          modoDemo ? 'hover:border-gray-300 cursor-pointer' : 'cursor-default'
        }`}
      >
        <span
          className="w-7 h-7 rounded-full text-white text-[11px] font-bold flex items-center justify-center"
          style={{ background: usuario.color }}
        >
          {usuario.iniciales}
        </span>
        <span className="text-left leading-tight">
          <span className="block text-[13px] font-semibold text-gray-900">
            {modoDemo ? info.nombre : usuario.nombre.split(' ')[0]}
          </span>
          <span className="block text-[11px] text-gray-500">
            {modoDemo ? 'Demo · cambiar rol' : info.nombre}
          </span>
        </span>
      </button>
      {KEYCLOAK_ENABLED && (
        <button onClick={cerrarSesion} title="Cerrar sesión" className="p-2 text-gray-400 hover:text-red-600">
          <LogOut size={16} />
        </button>
      )}
    </div>
  );
}
