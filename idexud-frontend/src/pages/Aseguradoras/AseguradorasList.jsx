// src/pages/Aseguradoras/AseguradorasList.jsx
// Directorio de aseguradoras. Usa el mismo sistema visual que el resto de la
// aplicación (antes tenía su propia paleta azul y dorada, letra Georgia,
// emojis como iconos y tarjetas que rebotaban al pasar el mouse).
import { useState, useMemo, useCallback, useEffect } from "react";
import { Mail, Pencil, Phone, Plus, Search, Trash2, User, X } from "lucide-react";
import DashboardHeader from "../../components/layout/DashboardHeader";

const BADGE_ESTADO = {
  ACTIVA: "badge-activa",
  POR_VENCER: "badge-por-vencer",
  VENCIDA: "badge-vencida",
  RENOVADA: "badge-renovada",
  ANULADA: "badge-anulada",
  BORRADOR: "badge-borrador",
  PENDIENTE_REVISION: "badge-borrador",
};
const textoEstado = (e = "") => {
  const t = e.replaceAll("_", " ").toLowerCase();
  return t.charAt(0).toUpperCase() + t.slice(1);
};

function LogoAseguradora({ nombre, dominio, size = 48 }) {
  const [fallo, setFallo] = useState(!dominio);
  const inicial = (nombre || "?")[0].toUpperCase();
  const lado = { width: size, height: size };

  if (!fallo && dominio) {
    return (
      <div style={lado} className="rounded-xl overflow-hidden flex-shrink-0 bg-white border border-gray-200 flex items-center justify-center">
        <img src={`https://logo.clearbit.com/${dominio}`} alt={nombre} onError={() => setFallo(true)} className="w-4/5 h-4/5 object-contain" />
      </div>
    );
  }
  return (
    <div
      style={lado}
      className="rounded-xl flex-shrink-0 bg-ud-naranja-50 text-ud-naranja-fuerte font-titular font-bold text-xl flex items-center justify-center"
      aria-hidden="true"
    >
      {inicial}
    </div>
  );
}

function Modal({ titulo, subtitulo, onCerrar, children, pie, ancho = "max-w-2xl" }) {
  useEffect(() => {
    const fn = (e) => e.key === "Escape" && onCerrar();
    window.addEventListener("keydown", fn);
    return () => window.removeEventListener("keydown", fn);
  }, [onCerrar]);
  return (
    <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4" onClick={onCerrar}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={titulo}
        onClick={(e) => e.stopPropagation()}
        className={`bg-white rounded-xl shadow-xl w-full ${ancho} max-h-[85dvh] flex flex-col overflow-hidden`}
      >
        <div className="px-6 py-4 border-b border-gray-200 flex items-start gap-4">
          <div className="flex-1 min-w-0">
            <h2 className="text-lg font-bold text-gray-900 [overflow-wrap:break-word]">{titulo}</h2>
            {subtitulo && <p className="text-sm text-gray-600 mt-0.5">{subtitulo}</p>}
          </div>
          <button onClick={onCerrar} className="p-1.5 rounded-lg text-gray-500 hover:bg-gray-100 hover:text-gray-800 transition-colors" aria-label="Cerrar">
            <X size={18} />
          </button>
        </div>
        <div className="overflow-y-auto flex-1 px-6 py-5">{children}</div>
        {pie && <div className="px-6 py-4 border-t border-gray-200 flex justify-end gap-2">{pie}</div>}
      </div>
    </div>
  );
}

function PolizasModal({ entidad, onCerrar }) {
  const [polizas, setPolizas] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let activo = true;
    setCargando(true);
    setError(null);
    polizasApi
      .listar({ aseguradora_id: entidad.id, por_pagina: 100 })
      .then(({ data }) => { if (activo) { setPolizas(data.items ?? []); setCargando(false); } })
      .catch(() => { if (activo) { setError("No se pudieron cargar las pólizas."); setCargando(false); } });
    return () => { activo = false; };
  }, [entidad.id]);

  return (
    <Modal
      titulo={entidad.nombre}
      subtitulo={cargando ? "Pólizas vinculadas" : `${polizas.length} pólizas vinculadas`}
      onCerrar={onCerrar}
      pie={<button onClick={onCerrar} className="btn-secondary">Cerrar</button>}
    >
      {cargando ? (
        <div className="space-y-2" aria-label="Cargando">
          {[1, 2, 3].map((i) => <div key={i} className="h-16 rounded-lg bg-gray-100 motion-safe:animate-pulse" />)}
        </div>
      ) : error ? (
        <p className="text-center py-10 text-sm text-red-700">{error}</p>
      ) : polizas.length === 0 ? (
        <p className="text-center py-10 text-sm text-gray-600">Esta aseguradora todavía no tiene pólizas vinculadas.</p>
      ) : (
        <ul className="divide-y divide-gray-200 border border-gray-200 rounded-lg">
          {polizas.map((p) => (
            <li key={p.id} className="px-4 py-3 grid grid-cols-[minmax(0,1fr)_auto] gap-2 items-center">
              <div className="min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-sm font-semibold text-gray-900 tabular-nums">{p.numero_poliza || "Sin número"}</span>
                  <span className={BADGE_ESTADO[p.estado] ?? "badge-borrador"}>{textoEstado(p.estado)}</span>
                </div>
                <p className="text-xs text-gray-600 truncate mt-0.5">{p.numero_contrato || p.objeto_contrato || "Sin contrato"}</p>
              </div>
              <div className="text-right">
                <p className="text-sm font-semibold text-gray-900 tabular-nums">{p.valor_asegurado_fmt || "Sin valor"}</p>
                <p className="text-xs text-gray-600">Hasta {p.vigencia_hasta_fmt || "sin fecha"}</p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Modal>
  );
}

const CAMPOS = [
  { label: "Nombre", key: "nombre", placeholder: "Ej: Seguros Sura S.A.", requerido: true },
  { label: "NIT", key: "nit", placeholder: "Ej: 890.903.790-1" },
  { label: "Persona de contacto", key: "contacto", placeholder: "Nombre y apellido" },
  { label: "Correo de contacto", key: "email", placeholder: "nombre@aseguradora.com", tipo: "email" },
  { label: "Teléfono", key: "telefono", placeholder: "Ej: 601 555 0000", tipo: "tel" },
  { label: "Dominio web (para el logo)", key: "dominio", placeholder: "Ej: sura.com.co" },
];

function FormModal({ aseguradora, onGuardar, onCerrar, errorExterno }) {
  const esEdicion = !!aseguradora?.id;
  const [form, setForm] = useState({ nombre: aseguradora?.nombre || "", nit: aseguradora?.nit || "", dominio: aseguradora?.dominio || "", telefono: aseguradora?.contacto_telefono || "", email: aseguradora?.contacto_email || "", contacto: aseguradora?.contacto_nombre || "" });
  const [cargando, setCargando] = useState(false);
  const set = (k) => (e) => setForm(f => ({ ...f, [k]: e.target.value }));

  const handleGuardar = async () => {
    if (!form.nombre.trim()) return;
    setCargando(true);
    await onGuardar({ ...form, id: aseguradora?.id });
    setCargando(false);
  };

  return (
    <Modal
      titulo={esEdicion ? `Editar ${aseguradora.nombre}` : "Registrar aseguradora"}
      onCerrar={onCerrar}
      ancho="max-w-lg"
      pie={<>
        <button onClick={onCerrar} className="btn-secondary">Cancelar</button>
        <button onClick={handleGuardar} disabled={cargando || !form.nombre.trim()} className="btn-primary">
          {cargando ? "Guardando…" : esEdicion ? "Guardar cambios" : "Registrar"}
        </button>
      </>}
    >
      <div className="space-y-4">
        {CAMPOS.map(({ label, key, placeholder, requerido, tipo }) => (
          <div key={key}>
            <label htmlFor={`aseg-${key}`} className="ud-label">
              {label}{requerido && <span className="text-red-700"> (obligatorio)</span>}
            </label>
            <input id={`aseg-${key}`} type={tipo ?? "text"} value={form[key]} onChange={set(key)} placeholder={placeholder} className="ud-input" />
          </div>
        ))}
        {errorExterno && (
          <p role="alert" className="px-3 py-2.5 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700">{errorExterno}</p>
        )}
      </div>
    </Modal>
  );
}

function InfoFila({ Icono, valor, href }) {
  const contenido = (
    <span className="flex items-center gap-2 min-w-0">
      <Icono size={14} className="text-gray-500 flex-shrink-0" aria-hidden="true" />
      <span className={`text-sm truncate ${href ? "text-ud-naranja-fuerte hover:underline" : "text-gray-700"}`}>{valor}</span>
    </span>
  );
  return href ? <a href={href} className="block rounded">{contenido}</a> : contenido;
}

function AseguradoraCard({ aseguradora, onVerPolizas, onEditar, onEliminar }) {
  const [confirmEliminar, setConfirmEliminar] = useState(false);
  const n = aseguradora.polizas_vinculadas ?? 0;

  return (
    <article className="ud-card flex flex-col" onMouseLeave={() => setConfirmEliminar(false)}>
      <div className="p-5 flex-1">
        <div className="flex gap-3 mb-4">
          <LogoAseguradora nombre={aseguradora.nombre} dominio={aseguradora.dominio} />
          <div className="min-w-0 flex-1">
            <h3 className="text-base font-bold text-gray-900 leading-snug truncate" title={aseguradora.nombre}>{aseguradora.nombre}</h3>
            {aseguradora.nit && <p className="text-xs text-gray-600 tabular-nums mt-0.5">NIT {aseguradora.nit}</p>}
          </div>
        </div>
        {(aseguradora.contacto_nombre || aseguradora.contacto_telefono || aseguradora.contacto_email) && (
          <div className="space-y-1.5 mb-4">
            {aseguradora.contacto_nombre && <InfoFila Icono={User} valor={aseguradora.contacto_nombre} />}
            {aseguradora.contacto_telefono && <InfoFila Icono={Phone} valor={aseguradora.contacto_telefono} href={`tel:${aseguradora.contacto_telefono}`} />}
            {aseguradora.contacto_email && <InfoFila Icono={Mail} valor={aseguradora.contacto_email} href={`mailto:${aseguradora.contacto_email}`} />}
          </div>
        )}
        <p className="text-sm text-gray-600">
          <span className="text-2xl font-semibold text-gray-900 tabular-nums mr-1.5">{n}</span>
          {n === 1 ? "póliza vinculada" : "pólizas vinculadas"}
        </p>
      </div>
      <div className="px-4 py-3 border-t border-gray-200 flex gap-2">
        <button onClick={() => onVerPolizas(aseguradora)} className="btn-secondary flex-1 justify-center">Ver pólizas</button>
        <button onClick={() => onEditar(aseguradora)} className="btn-secondary !px-2.5" aria-label={`Editar ${aseguradora.nombre}`} title="Editar">
          <Pencil size={16} aria-hidden="true" />
        </button>
        {!confirmEliminar ? (
          <button onClick={() => setConfirmEliminar(true)} className="btn-secondary !px-2.5 hover:!text-red-700 hover:!border-red-600" aria-label={`Eliminar ${aseguradora.nombre}`} title="Eliminar">
            <Trash2 size={16} aria-hidden="true" />
          </button>
        ) : (
          <button onClick={() => onEliminar(aseguradora)} className="btn-secondary !text-red-700 !border-red-600 !bg-red-50">
            Confirmar
          </button>
        )}
      </div>
    </article>
  );
}

// ── Import del cliente API centralizado ──────────────────────────
import { aseguradorasApi, polizasApi } from "../../services/api";

// ── COMPONENTE PRINCIPAL ───────────────────────────────────────────
export default function AseguradorasList() {
  const [aseguradoras, setAseguradoras] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [errorGuardar, setErrorGuardar] = useState(null);

  const fetchAseguradoras = useCallback(async () => {
    setCargando(true);
    try {
      const { data } = await aseguradorasApi.listar();
      setAseguradoras(data);
    } catch (err) {
      console.error("Error cargando aseguradoras:", err);
    } finally {
      setCargando(false);
    }
  }, []);

  useEffect(() => { fetchAseguradoras(); }, [fetchAseguradoras]);

  const [busqueda, setBusqueda] = useState("");
  const [orden, setOrden] = useState("polizas");
  const [modalPolizas, setModalPolizas] = useState(null);
  const [modalForm, setModalForm] = useState(null);

  const filtradas = useMemo(() => {
    const q = busqueda.toLowerCase().trim();
    let lista = q ? aseguradoras.filter(a => a.nombre.toLowerCase().includes(q) || (a.nit || "").includes(q)) : [...aseguradoras];
    if (orden === "polizas") lista.sort((a, b) => (b.polizas_vinculadas || 0) - (a.polizas_vinculadas || 0));
    if (orden === "nombre") lista.sort((a, b) => a.nombre.localeCompare(b.nombre));
    return lista;
  }, [aseguradoras, busqueda, orden]);

  const handleGuardar = useCallback(async (data) => {
    setErrorGuardar(null);
    // Nombres de campo del formulario → esquema del backend
    const payload = {
      nombre: data.nombre,
      nit: data.nit,
      contacto_nombre: data.contacto || null,
      contacto_email: data.email || null,
      contacto_telefono: data.telefono || null,
    };
    try {
      if (data.id) {
        const { data: guardada } = await aseguradorasApi.actualizar(data.id, payload);
        // 'dominio' solo existe en el frontend; el conteo de pólizas no cambia
        setAseguradoras(prev => prev.map(a => a.id === data.id
          ? { ...a, ...guardada, dominio: data.dominio || null }
          : a));
      } else {
        const { data: nueva } = await aseguradorasApi.crear(payload);
        setAseguradoras(prev => [...prev, { ...nueva, polizas_vinculadas: 0, dominio: data.dominio || null }]);
      }
      setModalForm(null);
    } catch (err) {
      const detalle = err.response?.data?.detail;
      setErrorGuardar(
        (typeof detalle === 'string' ? detalle : null)
        ?? (Array.isArray(detalle) ? detalle.map(e => e.mensaje ?? e.msg).join(' | ') : null)
        ?? err.mensajeUsuario
        ?? "No se pudo guardar la aseguradora."
      );
    }
  }, []);

  const handleEliminar = useCallback(async (a) => {
    if (!window.confirm(`¿Eliminar ${a.nombre}? Esta acción no se puede deshacer.`)) return;
    try {
      await aseguradorasApi.eliminar(a.id);
      // Actualización local inmediata + refetch de confirmación
      setAseguradoras(prev => prev.filter(x => x.id !== a.id));
      fetchAseguradoras();
    } catch (err) {
      alert(err.mensajeUsuario ?? "No se pudo eliminar. Verifique que no tenga pólizas vinculadas.");
    }
  }, [fetchAseguradoras]);

  const totalPolizas = aseguradoras.reduce((s, a) => s + (a.polizas_vinculadas || 0), 0);

  if (cargando && aseguradoras.length === 0) {
    return <p className="p-10 text-center text-sm text-gray-600">Cargando aseguradoras…</p>;
  }

  return (
    <div className="space-y-5">
      <DashboardHeader
        title="Aseguradoras"
        subtitle="Directorio de entidades aseguradoras vinculadas a las garantías contractuales del IDEXUD."
        stats={[
          { label: 'Aseguradoras', value: aseguradoras.length, desc: 'Entidades registradas' },
          { label: 'Pólizas',      value: totalPolizas,        desc: 'Garantías vinculadas'  },
        ]}
      >
        <button onClick={() => setModalForm({})} className="btn-primary h-9">
          <Plus size={16} aria-hidden="true" /> Nueva aseguradora
        </button>
      </DashboardHeader>

      <div className="flex gap-3 flex-wrap">
        <label className="relative flex-1 min-w-[220px]">
          <span className="sr-only">Buscar aseguradora</span>
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" aria-hidden="true" />
          <input value={busqueda} onChange={e => setBusqueda(e.target.value)} placeholder="Buscar por nombre, NIT o contacto…" className="ud-input !pl-9" />
        </label>
        <label className="w-auto">
          <span className="sr-only">Ordenar</span>
          <select value={orden} onChange={e => setOrden(e.target.value)} className="ud-input !w-auto">
            <option value="polizas">Más pólizas primero</option>
            <option value="nombre">Nombre, de la A a la Z</option>
          </select>
        </label>
      </div>

      {filtradas.length === 0 ? (
        <div className="text-center py-16 px-6 border-2 border-dashed border-gray-300 rounded-xl text-gray-600">
          <Search size={32} className="mx-auto mb-3 text-gray-500" aria-hidden="true" />
          Sin resultados para «<strong>{busqueda}</strong>».
        </div>
      ) : (
        <div className="grid gap-4 [grid-template-columns:repeat(auto-fill,minmax(min(100%,290px),1fr))]">
          {filtradas.map((a) => (
            <AseguradoraCard key={a.id} aseguradora={a} onVerPolizas={() => setModalPolizas(a)} onEditar={() => setModalForm(a)} onEliminar={handleEliminar} />
          ))}
        </div>
      )}

      {modalPolizas && <PolizasModal entidad={modalPolizas} onCerrar={() => setModalPolizas(null)} />}
      {modalForm !== null && (
        <FormModal
          aseguradora={Object.keys(modalForm).length ? modalForm : null}
          onGuardar={handleGuardar}
          onCerrar={() => { setModalForm(null); setErrorGuardar(null); }}
          errorExterno={errorGuardar}
        />
      )}
    </div>
  );
}
