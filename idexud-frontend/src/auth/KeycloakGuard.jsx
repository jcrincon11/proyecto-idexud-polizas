/**
 * src/auth/KeycloakGuard.jsx
 * ===========================
 * Guarda de autenticación con Keycloak (SSO institucional).
 *
 * - VITE_KEYCLOAK_ENABLED !== 'true' → pasa directo (modo demo; el backend debe
 *   estar en AUTH_MODE=dev o rechazará las peticiones).
 * - VITE_KEYCLOAK_ENABLED === 'true' → login obligatorio con PKCE; el token se
 *   renueva solo antes de vencer y se adjunta en cada petición (services/api.js).
 */

import { useCallback, useEffect, useState } from 'react';
import keycloak from './keycloak';
import { KEYCLOAK_ENABLED, sesion } from '../services/api';

function PantallaCarga() {
  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-gray-50 gap-4">
      <div className="w-12 h-12 border-4 border-ud-naranja border-t-transparent rounded-full motion-safe:animate-spin" />
      <p className="text-sm text-gray-500 font-medium">Verificando sesión institucional…</p>
      <p className="text-xs text-gray-500">Universidad Distrital Francisco José de Caldas</p>
    </div>
  );
}

function PantallaError({ onReintentar }) {
  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-gray-50 gap-4">
      <p className="text-sm font-semibold text-red-700">No se pudo conectar con el servidor de autenticación</p>
      <p className="text-xs text-gray-500 max-w-xs text-center">
        Verifique que Keycloak esté disponible y que las variables VITE_KEYCLOAK_* sean correctas.
      </p>
      <button onClick={onReintentar} className="btn-primary">Reintentar</button>
    </div>
  );
}

function GuardKeycloak({ children }) {
  const [estado, setEstado] = useState('cargando'); // cargando | autenticado | error

  const inicializar = useCallback(() => {
    setEstado('cargando');
    keycloak
      .init({ onLoad: 'login-required', checkLoginIframe: false, pkceMethod: 'S256' })
      .then((autenticado) => {
        if (!autenticado) {
          keycloak.login();
          return;
        }
        sesion.guardarToken(keycloak.token);
        keycloak.onTokenExpired = () => {
          keycloak
            .updateToken(30)
            .then(() => sesion.guardarToken(keycloak.token))
            .catch(() => {
              sesion.borrarToken();
              keycloak.login();
            });
        };
        keycloak.onAuthLogout = () => sesion.borrarToken();
        setEstado('autenticado');
      })
      .catch(() => setEstado('error'));
  }, []);

  useEffect(() => {
    inicializar();
  }, [inicializar]);

  if (estado === 'cargando') return <PantallaCarga />;
  if (estado === 'error') return <PantallaError onReintentar={inicializar} />;
  return children;
}

export default function KeycloakGuard({ children }) {
  return KEYCLOAK_ENABLED ? <GuardKeycloak>{children}</GuardKeycloak> : children;
}

export const cerrarSesion = () => {
  sesion.borrarToken();
  if (KEYCLOAK_ENABLED) keycloak.logout({ redirectUri: window.location.origin });
};
