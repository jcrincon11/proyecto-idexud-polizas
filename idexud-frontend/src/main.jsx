import { StrictMode, Suspense, lazy } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Routes, Route, Link } from 'react-router-dom';
import { MapPinOff } from 'lucide-react';
import { Vacio } from './components/ui/Estados';
import { Toaster } from 'sonner';
import './index.css';
import Layout from './components/layout/Layout.jsx';
import { AuthProvider } from './context/AuthContext';
import KeycloakGuard from './auth/KeycloakGuard.jsx';
import { Cargando } from './components/ui/Estados.jsx';

// Ruta inexistente: se avisa en lugar de llevar a Inicio sin explicación.
function NoEncontrada() {
  return (
    <div className="ud-card">
      <Vacio icono={MapPinOff} titulo="Página no encontrada" texto="La dirección no existe o fue movida.">
        <Link to="/" className="mt-2 text-sm font-semibold text-ud-naranja-fuerte hover:underline">Ir al inicio</Link>
      </Vacio>
    </div>
  );
}

// Carga diferida por ruta (N-14): cada página se descarga solo cuando se visita.
const DashboardGeneral = lazy(() => import('./pages/Dashboard/DashboardGeneral.jsx'));
const TableroEjecutivo = lazy(() => import('./pages/Tablero/TableroEjecutivo.jsx'));
const PolizasList = lazy(() => import('./pages/Polizas/PolizasList.jsx'));
const PolizaDetail = lazy(() => import('./pages/Polizas/PolizaDetail.jsx'));
const PorVencerPage = lazy(() => import('./pages/PorVencer/PorVencerPage.jsx'));
const CarteraList = lazy(() => import('./pages/Cartera/CarteraList.jsx'));
const ProyectosList = lazy(() => import('./pages/Proyectos/ProyectosList.jsx'));
const SiniestrosPage = lazy(() => import('./pages/Siniestros/SiniestrosPage.jsx'));
const CoberturaPage = lazy(() => import('./pages/Cobertura/CoberturaPage.jsx'));
const RiesgoPage = lazy(() => import('./pages/Riesgo/RiesgoPage.jsx'));
const SecopPage = lazy(() => import('./pages/Secop/SecopPage.jsx'));
const AsistentePage = lazy(() => import('./pages/Asistente/AsistentePage.jsx'));
const CorredoresList = lazy(() => import('./pages/Corredores/CorredoresList.jsx'));
const AseguradorasList = lazy(() => import('./pages/Aseguradoras/AseguradorasList.jsx'));
const AlertasPage = lazy(() => import('./pages/Alertas/AlertasPage.jsx'));
const AuditoriaPage = lazy(() => import('./pages/Auditoria/AuditoriaPage.jsx'));
const ConfiguracionPage = lazy(() => import('./pages/Configuracion/ConfiguracionPage.jsx'));
const PortalCorredor = lazy(() => import('./pages/Portal/PortalCorredor.jsx'));

const pagina = (Componente) => (
  <Suspense fallback={<Cargando />}>
    <Componente />
  </Suspense>
);

/** Aplicación interna: exige sesión (Keycloak) o modo demo. */
function AppInterna() {
  return (
    <KeycloakGuard>
      <AuthProvider>
        <Routes>
          <Route element={<Layout />}>
            <Route path="/" element={pagina(DashboardGeneral)} />
            <Route path="/tablero" element={pagina(TableroEjecutivo)} />
            <Route path="/polizas" element={pagina(PolizasList)} />
            <Route path="/polizas/:id" element={pagina(PolizaDetail)} />
            <Route path="/por-vencer" element={pagina(PorVencerPage)} />
            <Route path="/cartera" element={pagina(CarteraList)} />
            <Route path="/proyectos" element={pagina(ProyectosList)} />
            <Route path="/siniestros" element={pagina(SiniestrosPage)} />
            <Route path="/cobertura" element={pagina(CoberturaPage)} />
            <Route path="/riesgo" element={pagina(RiesgoPage)} />
            <Route path="/secop" element={pagina(SecopPage)} />
            <Route path="/asistente" element={pagina(AsistentePage)} />
            <Route path="/corredores" element={pagina(CorredoresList)} />
            <Route path="/aseguradoras" element={pagina(AseguradorasList)} />
            <Route path="/alertas" element={pagina(AlertasPage)} />
            <Route path="/auditoria" element={pagina(AuditoriaPage)} />
            <Route path="/configuracion" element={pagina(ConfiguracionPage)} />
            <Route path="*" element={<NoEncontrada />} />
          </Route>
        </Routes>
      </AuthProvider>
    </KeycloakGuard>
  );
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <Toaster position="top-right" richColors expand={false} toastOptions={{ duration: 3500 }} />
    <BrowserRouter>
      <Routes>
        {/* Portal público del corredor: fuera del login, protegido por el token del enlace */}
        <Route path="/portal/:token" element={pagina(PortalCorredor)} />
        <Route path="/*" element={<AppInterna />} />
      </Routes>
    </BrowserRouter>
  </StrictMode>,
);
