/**
 * src/components/layout/Layout.jsx
 * ==================================
 * Estructura principal: menú lateral por secciones, barra superior con
 * búsqueda global (Ctrl+K), campanita de notificaciones y usuario.
 */

import { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import {
  LayoutDashboard, FileText, AlertTriangle, Wallet, Bell, Settings, ChevronLeft,
  ChevronRight, Building2, Users, FolderKanban, BarChart3, ShieldCheck, Gauge,
  Landmark, LifeBuoy, History, Search, Sparkles,
} from 'lucide-react';

import { UserRolBadge, useAuth } from '../../context/AuthContext';
import { polizasApi, API_URL } from '../../services/api';
import Campanita from './Campanita';
import BusquedaGlobal from './BusquedaGlobal';

const SECCIONES = [
  {
    titulo: null,
    items: [
      { label: 'Inicio', icon: LayoutDashboard, href: '/', descripcion: 'Panel de control' },
      { label: 'Tablero ejecutivo', icon: BarChart3, href: '/tablero', descripcion: 'Indicadores y vencimientos' },
    ],
  },
  {
    titulo: 'Operación',
    items: [
      { label: 'Pólizas', icon: FileText, href: '/polizas', descripcion: 'Gestión de pólizas' },
      { label: 'Por vencer', icon: AlertTriangle, href: '/por-vencer', descripcion: 'Vencimientos próximos', badge: true },
      { label: 'Cartera', icon: Wallet, href: '/cartera', descripcion: 'Legalización y cartera' },
      { label: 'Proyectos', icon: FolderKanban, href: '/proyectos', descripcion: 'Proyectos SIEXUD' },
      { label: 'Siniestros', icon: LifeBuoy, href: '/siniestros', descripcion: 'Reclamaciones a aseguradoras' },
    ],
  },
  {
    titulo: 'Control',
    items: [
      { label: 'Cobertura', icon: ShieldCheck, href: '/cobertura', descripcion: 'Semáforo de amparos por contrato' },
      { label: 'Riesgo', icon: Gauge, href: '/riesgo', descripcion: 'Índice de riesgo' },
      { label: 'SECOP II', icon: Landmark, href: '/secop', descripcion: 'Cruce con datos abiertos' },
      { label: 'Asistente', icon: Sparkles, href: '/asistente', descripcion: 'Preguntas con IA' },
    ],
  },
  {
    titulo: 'Entidades',
    items: [
      { label: 'Corredores', icon: Users, href: '/corredores', descripcion: 'Corredores de seguros' },
      { label: 'Aseguradoras', icon: Building2, href: '/aseguradoras', descripcion: 'Aseguradoras' },
    ],
  },
  {
    titulo: 'Sistema',
    items: [
      { label: 'Alertas', icon: Bell, href: '/alertas', descripcion: 'Motor de alertas' },
      { label: 'Auditoría', icon: History, href: '/auditoria', descripcion: 'Bitácora de cambios', roles: ['JURIDICA'] },
      { label: 'Configuración', icon: Settings, href: '/configuracion', descripcion: 'Parámetros del sistema' },
    ],
  },
];

const TODOS = SECCIONES.flatMap((s) => s.items);

function NavItem({ item, collapsed, porVencer }) {
  const Icon = item.icon;
  return (
    <NavLink
      to={item.href}
      end={item.href === '/'}
      title={collapsed ? item.label : undefined}
      className={({ isActive }) =>
        `flex items-center gap-3 px-3 py-2 rounded-lg transition-all ${
          isActive ? 'bg-ud-naranja text-white shadow-md' : 'text-gray-400 hover:bg-white/10 hover:text-white'
        }`
      }
    >
      <Icon size={17} className="flex-shrink-0" />
      {!collapsed && <span className="text-sm font-medium flex-1">{item.label}</span>}
      {!collapsed && item.badge && porVencer > 0 && (
        <span className="bg-ud-amarillo text-ud-gris-900 text-[10px] font-bold px-1.5 py-0.5 rounded-full">
          {porVencer}
        </span>
      )}
    </NavLink>
  );
}

function Sidebar({ collapsed, onToggle, porVencer }) {
  const { tieneRol } = useAuth();
  return (
    <aside className={`fixed left-0 top-0 h-full z-40 bg-ud-gris-900 flex flex-col transition-all duration-300 ${collapsed ? 'w-[68px]' : 'w-[240px]'}`}>
      <div className="p-4 border-b border-white/10 flex items-center gap-3">
        <div className="w-8 h-8 rounded bg-ud-naranja flex items-center justify-center text-white font-bold flex-shrink-0">IX</div>
        {!collapsed && (
          <div className="leading-tight">
            <span className="block text-white font-semibold">IDEXUD</span>
            <span className="block text-[10px] text-gray-500">Pólizas y cartera</span>
          </div>
        )}
      </div>
      <nav className="flex-1 overflow-y-auto p-3 space-y-4">
        {SECCIONES.map((s, i) => {
          const visibles = s.items.filter((it) => !it.roles || tieneRol(...it.roles));
          if (!visibles.length) return null;
          return (
            <div key={i} className="space-y-0.5">
              {s.titulo && !collapsed && (
                <p className="px-3 pb-1 text-[10px] font-bold uppercase tracking-widest text-gray-600">{s.titulo}</p>
              )}
              {visibles.map((item) => (
                <NavItem key={item.href} item={item} collapsed={collapsed} porVencer={porVencer} />
              ))}
            </div>
          );
        })}
      </nav>
      <div className="p-3 border-t border-white/10">
        <button onClick={onToggle} className="w-full flex justify-center text-gray-500 hover:text-white" aria-label="Contraer menú">
          {collapsed ? <ChevronRight /> : <ChevronLeft />}
        </button>
      </div>
    </aside>
  );
}

// /health vive fuera de /api/v1 (nginx lo publica en la raíz).
const URL_SALUD = API_URL.replace(/\/api\/v1\/?$/, '') + '/health';

function AvisoDemo() {
  return (
    <span
      className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-amber-100 border border-amber-300 text-amber-800 text-[11px] font-bold uppercase tracking-wide"
      title="La aplicación usa una copia de la base con datos ficticios. No se envían correos."
    >
      <span className="w-1.5 h-1.5 rounded-full bg-amber-500" />
      Modo demo · datos ficticios
    </span>
  );
}

function Topbar({ izquierda, pagina, onBuscar, modoDemo }) {
  return (
    <header
      className="fixed top-0 right-0 z-30 h-14 bg-white border-b border-gray-100 flex items-center justify-between gap-4 px-6 transition-all duration-300"
      style={{ left: izquierda }}
    >
      <div className="flex flex-col min-w-0">
        <span className="text-[10px] text-gray-400 uppercase tracking-wider truncate">{pagina?.descripcion}</span>
        <h1 className="text-base font-bold text-gray-800 truncate">{pagina?.label ?? 'IDEXUD'}</h1>
      </div>
      {modoDemo && <AvisoDemo />}
      <div className="flex items-center gap-3">
        <button
          onClick={onBuscar}
          className="hidden md:flex items-center gap-2 w-64 px-3 py-1.5 rounded-lg border border-gray-200 bg-gray-50 text-sm text-gray-400 hover:border-gray-300"
        >
          <Search size={14} />
          <span className="flex-1 text-left">Buscar…</span>
          <kbd className="text-[10px] font-semibold border border-gray-200 rounded px-1.5 py-0.5 bg-white">Ctrl K</kbd>
        </button>
        <button onClick={onBuscar} className="md:hidden p-2 text-gray-500" aria-label="Buscar"><Search size={18} /></button>
        <Campanita />
        <div className="h-6 w-px bg-gray-100" />
        <UserRolBadge />
      </div>
    </header>
  );
}

export default function Layout({ children }) {
  const [collapsed, setCollapsed] = useState(false);
  const [porVencer, setPorVencer] = useState(0);
  const [buscando, setBuscando] = useState(false);
  const location = useLocation();

  useEffect(() => {
    polizasApi
      .listar({ estado: 'POR_VENCER', por_pagina: 1 })
      .then(({ data }) => setPorVencer(data.total ?? 0))
      .catch(() => {});
  }, []);

  const [modoDemo, setModoDemo] = useState(false);
  useEffect(() => {
    fetch(URL_SALUD)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => setModoDemo(Boolean(d?.modo_demo)))
      .catch(() => {});
  }, []);

  useEffect(() => {
    const atajo = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setBuscando(true);
      }
    };
    window.addEventListener('keydown', atajo);
    return () => window.removeEventListener('keydown', atajo);
  }, []);

  const pagina = [...TODOS]
    .sort((a, b) => b.href.length - a.href.length)
    .find((it) => (it.href === '/' ? location.pathname === '/' : location.pathname.startsWith(it.href)));
  const ancho = collapsed ? '68px' : '240px';

  return (
    <div className="min-h-screen bg-gray-50">
      <Sidebar collapsed={collapsed} onToggle={() => setCollapsed(!collapsed)} porVencer={porVencer} />
      <Topbar izquierda={ancho} pagina={pagina} onBuscar={() => setBuscando(true)} modoDemo={modoDemo} />
      <main className="transition-all duration-300 pt-14" style={{ marginLeft: ancho }}>
        <div className="p-6 max-w-screen-xl mx-auto">{children ?? <Outlet />}</div>
      </main>
      {buscando && <BusquedaGlobal onCerrar={() => setBuscando(false)} />}
    </div>
  );
}
