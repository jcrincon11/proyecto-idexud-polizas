/**
 * src/services/api.js
 * ====================
 * Cliente HTTP central (Axios) para el backend FastAPI.
 *
 * Autenticación (E-04 / E-05 / E-06):
 *   - Con Keycloak (VITE_KEYCLOAK_ENABLED=true) se envía el JWT del usuario en
 *     Authorization: Bearer. El backend valida firma, emisor y roles.
 *   - Sin Keycloak (modo demo, backend con AUTH_MODE=dev) se envía el rol
 *     elegido en el selector de la demo (header X-Dev-Rol). El backend rechaza
 *     este modo si AUTH_MODE=keycloak, así que no sirve en producción.
 *   - El frontend YA NO lleva ninguna API key: cualquier variable VITE_* queda
 *     en texto plano dentro del JavaScript publicado.
 *
 * Nunca se imprimen cabeceras ni tokens en consola (E-07).
 */

import axios from 'axios';

export const KEYCLOAK_ENABLED = import.meta.env.VITE_KEYCLOAK_ENABLED === 'true';
export const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000/api/v1';

const CLAVE_TOKEN = 'idexud_token';
const CLAVE_ROL_DEV = 'idexud_dev_rol';

export const sesion = {
  token: () => localStorage.getItem(CLAVE_TOKEN),
  guardarToken: (t) => localStorage.setItem(CLAVE_TOKEN, t ?? ''),
  borrarToken: () => localStorage.removeItem(CLAVE_TOKEN),
  rolDev: () => localStorage.getItem(CLAVE_ROL_DEV) || 'ADMIN',
  guardarRolDev: (rol) => localStorage.setItem(CLAVE_ROL_DEV, rol),
};

const api = axios.create({
  baseURL: API_URL,
  timeout: 30_000,
  headers: { Accept: 'application/json' },
  // Listas como ids=1&ids=2 (lo que espera FastAPI), no ids[]=1&ids[]=2
  paramsSerializer: { indexes: null },
});

api.interceptors.request.use((config) => {
  const token = sesion.token();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  } else if (!KEYCLOAK_ENABLED) {
    config.headers['X-Dev-Rol'] = sesion.rolDev();
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const status = error.response?.status;
    let detail = error.response?.data?.detail;

    // Las descargas (responseType blob) traen el error como Blob JSON.
    if (error.response?.data instanceof Blob) {
      try {
        detail = JSON.parse(await error.response.data.text())?.detail;
      } catch { /* sin detalle legible */ }
    }

    const mensajes = {
      400: 'Solicitud inválida. Revise los datos enviados.',
      401: 'Su sesión expiró. Inicie sesión nuevamente.',
      403: 'No tiene permisos para realizar esta acción.',
      404: 'El recurso solicitado no fue encontrado.',
      409: 'Ya existe un registro con estos datos.',
      413: 'El archivo es demasiado grande.',
      422: 'Los datos enviados no son válidos.',
      500: 'Error interno del servidor. Contacte al administrador.',
      503: 'El servidor no está disponible. Intente más tarde.',
    };

    error.mensajeUsuario =
      (typeof detail === 'string' ? detail : null)
      ?? mensajes[status]
      ?? (error.code === 'ECONNABORTED'
        ? 'El servidor tardó demasiado en responder.'
        : 'No hay conexión con el servidor.');

    if (status === 401 && KEYCLOAK_ENABLED) sesion.borrarToken();
    return Promise.reject(error);
  },
);

export default api;

// ── Descarga de archivos (ZIP, PDF, Excel, ICS) con las credenciales ─────────
function nombreDesdeCabecera(response, porDefecto) {
  const cd = response.headers['content-disposition'] || '';
  const utf8 = cd.match(/filename\*=UTF-8''([^;]+)/i);
  if (utf8) return decodeURIComponent(utf8[1]);
  const simple = cd.match(/filename="?([^";]+)"?/i);
  return simple?.[1] ?? porDefecto;
}

export async function descargarArchivo(ruta, nombrePorDefecto, params) {
  const response = await api.get(ruta, { params, responseType: 'blob', timeout: 120_000 });
  const url = URL.createObjectURL(response.data);
  const a = document.createElement('a');
  a.href = url;
  a.download = nombreDesdeCabecera(response, nombrePorDefecto);
  document.body.appendChild(a);
  a.click();
  setTimeout(() => {
    URL.revokeObjectURL(url);
    a.remove();
  }, 500);
}

/** Abre un documento (PDF/imagen) en una pestaña nueva usando las credenciales. */
export async function verArchivo(ruta) {
  const ventana = window.open('', '_blank');
  try {
    const response = await api.get(ruta, { params: { inline: true }, responseType: 'blob' });
    const url = URL.createObjectURL(response.data);
    if (ventana) ventana.location.href = url;
    else window.location.href = url;
  } catch (e) {
    ventana?.close();
    throw e;
  }
}

// ── Helpers por recurso ───────────────────────────────────────────────────────

export const authApi = {
  yo: () => api.get('/me'),
};

export const polizasApi = {
  listar: (params) => api.get('/polizas/', { params }),
  obtener: (id) => api.get(`/polizas/${id}`),
  crear: (body) => api.post('/polizas/', body),
  actualizar: (id, body) => api.put(`/polizas/${id}`, body),
  eliminar: (id) => api.delete(`/polizas/${id}`),
  anular: (id, motivo) => api.delete(`/polizas/${id}`, { params: { motivo } }),
  stats: () => api.get('/polizas/dashboard/stats'),
  historial: (id) => api.get(`/polizas/${id}/historial`),
  sugerenciasProyecto: (id) => api.get(`/polizas/${id}/sugerencias-proyecto`),
  vincularProyecto: (id, proyectoId) => api.put(`/polizas/${id}/proyecto`, { proyecto_siexud_id: proyectoId }),
  crearEnlaceCorredor: (id, body) => api.post(`/polizas/${id}/enlace-corredor`, body),
  crearEnlacesEnBloque: (body) => api.post('/polizas/enlaces-corredor', body),
  expediente: (id, numero) => descargarArchivo(`/polizas/${id}/expediente.zip`, `expediente-${numero ?? id}.zip`),
  extraerPdf: (archivo) => {
    const fd = new FormData();
    fd.append('archivo', archivo);
    return api.post('/polizas/extraer-pdf', fd, { timeout: 180_000 });
  },
};

export const documentosApi = {
  listar: (polizaId) => api.get(`/polizas/${polizaId}/documentos`),
  subir: (polizaId, archivo, tipo, descripcion) => {
    const fd = new FormData();
    fd.append('archivo', archivo);
    fd.append('tipo', tipo);
    if (descripcion) fd.append('descripcion', descripcion);
    return api.post(`/polizas/${polizaId}/documentos`, fd, { timeout: 120_000 });
  },
  ver: (id) => verArchivo(`/documentos/${id}/descargar`),
  descargar: (id, nombre) => descargarArchivo(`/documentos/${id}/descargar`, nombre),
  eliminar: (id) => api.delete(`/documentos/${id}`),
};

export const alertasApi = {
  listar: (params) => api.get('/alertas', { params }),
  stats: () => api.get('/alertas/stats'),
  actualizar: (id, body) => api.patch(`/alertas/${id}`, body),
  marcarLeidas: () => api.post('/alertas/marcar-leidas'),
};

export const schedulerApi = {
  estado: () => api.get('/admin/scheduler'),
  ejecutar: (tarea) => api.post(`/admin/scheduler/${tarea}/ejecutar`, null, { timeout: 300_000 }),
};

export const auditoriaApi = {
  listar: (params) => api.get('/auditoria', { params }),
};

export const siniestrosApi = {
  listar: (params) => api.get('/siniestros', { params }),
  crear: (body) => api.post('/siniestros', body),
  actualizar: (id, body) => api.patch(`/siniestros/${id}`, body),
};

export const configuracionApi = {
  listar: () => api.get('/configuracion'),
  guardar: (clave, valor) => api.put(`/configuracion/${clave}`, { valor }),
};

export const analiticaApi = {
  tablero: () => api.get('/dashboard/ejecutivo'),
  cobertura: () => api.get('/cobertura'),
  coberturaProyecto: (id) => api.get(`/proyectos/${id}/cobertura`),
  guardarRequisitos: (id, requisitos) => api.put(`/proyectos/${id}/requisitos`, requisitos),
  simularProrroga: (body) => api.post('/simulador/prorroga', body),
  riesgo: () => api.get('/riesgo'),
  vincularTodas: () => api.post('/admin/vincular-proyectos', null, { timeout: 120_000 }),
  secopHallazgos: (params) => api.get('/secop/hallazgos', { params }),
  secopSincronizar: () => api.post('/secop/sincronizar', null, { timeout: 300_000 }),
  secopProyecto: (id) => api.get(`/proyectos/${id}/secop`),
  mapa: () => api.get('/mapa/departamentos'),
  buscar: (q) => api.get('/buscar', { params: { q } }),
  calendarioIcs: () => descargarArchivo('/calendario/vencimientos.ics', 'vencimientos-idexud.ics'),
  informePdf: () => descargarArchivo('/reportes/informe.pdf', 'informe-idexud.pdf'),
  expedienteProyecto: (id) => descargarArchivo(`/proyectos/${id}/expediente.zip`, `expediente-proyecto-${id}.zip`),
};

export const asistenteApi = {
  estado: () => api.get('/ia/estado'),
  // La IA local (Ollama) puede tardar; se da hasta 5 minutos
  preguntar: (pregunta) => api.post('/asistente', { pregunta }, { timeout: 300_000 }),
};

export const reportesApi = {
  excelCartera: () => descargarArchivo('/reportes/excel', 'cartera-idexud.xlsx'),
  // Solo las pólizas seleccionadas en el listado (acción masiva)
  excelSeleccion: (ids) => descargarArchivo('/reportes/excel', 'polizas-seleccion-idexud.xlsx', { ids }),
};

export const aseguradorasApi = {
  listar: () => api.get('/aseguradoras'),
  crear: (body) => api.post('/aseguradoras/', body),
  actualizar: (id, body) => api.put(`/aseguradoras/${id}`, body),
  eliminar: (id) => api.delete(`/aseguradoras/${id}`),
};

export const contratistasApi = {
  listar: () => api.get('/contratistas/'),
  crear: (body) => api.post('/contratistas/', body),
};

export const seedApi = {
  demo: () => api.post('/seed/demo'),
};

export const checklistApi = {
  obtener: (polizaId) => api.get(`/polizas/${polizaId}/checklist`),
  actualizar: (polizaId, cambios) => api.patch(`/polizas/${polizaId}/checklist`, cambios),
};

export const anexosApi = {
  listar: (polizaId) => api.get(`/polizas/${polizaId}/anexos`),
  crear: (polizaId, body) => api.post(`/polizas/${polizaId}/anexos`, body),
};

export const carteraApi = {
  listar: (params) => api.get('/cartera/', { params }),
  resumen: () => api.get('/cartera/resumen'),
  obtener: (id) => api.get(`/cartera/${id}`),
  actualizar: (id, cambios) => api.patch(`/cartera/${id}`, cambios),
};

export const corredoresApi = {
  listar: (params) => api.get('/corredores', { params }),
  crear: (body) => api.post('/corredores', body),
};

export const solicitudesApi = {
  listar: () => api.get('/solicitudes'),
  crear: (body) => api.post('/solicitudes', body),
  obtener: (id) => api.get(`/solicitudes/${id}`),
};

export const siexudApi = {
  sincronizar: () => api.post('/sincronizar', null, { timeout: 300_000 }),
};

export const proyectosApi = {
  listar: (params) => api.get('/proyectos', { params }),
  opciones: (q) => api.get('/proyectos/opciones', { params: q ? { q } : {} }),
};

// ── Portal público del corredor (sin sesión; el token del enlace es la credencial)
const apiPublica = axios.create({ baseURL: API_URL, timeout: 120_000 });
export const portalApi = {
  ver: (token) => apiPublica.get(`/portal/${encodeURIComponent(token)}`),
  subir: (token, archivo) => {
    const fd = new FormData();
    fd.append('archivo', archivo);
    return apiPublica.post(`/portal/${encodeURIComponent(token)}/documento`, fd);
  },
};
