import { useState } from "react";
import { AlertTriangle, Check, Download, Loader2 } from "lucide-react";
import { reportesApi } from "../services/api";

// ════════════════════════════════════════════════════════════════════
// ExportButton: descarga el Excel de cartera que genera el backend
// (openpyxl). Va por el cliente central, así que lleva las credenciales
// del usuario y respeta VITE_API_URL (E-05 / E-16).
// ════════════════════════════════════════════════════════════════════

const ESTADOS = {
  idle: { label: "Exportar Excel", Icono: Download, clase: "" },
  cargando: { label: "Generando…", Icono: Loader2, clase: "", girar: true },
  exito: { label: "Descargado", Icono: Check, clase: "!text-green-700 !border-green-600" },
  error: { label: "No se pudo generar", Icono: AlertTriangle, clase: "!text-red-700 !border-red-600" },
};

export default function ExportButton() {
  const [estado, setEstado] = useState("idle");

  const descargar = async () => {
    setEstado("cargando");
    try {
      await reportesApi.excelCartera();
      setEstado("exito");
      setTimeout(() => setEstado("idle"), 3000);
    } catch {
      setEstado("error");
      setTimeout(() => setEstado("idle"), 4000);
    }
  };

  const { label, Icono, clase, girar } = ESTADOS[estado];

  return (
    <button
      onClick={estado === "idle" ? descargar : undefined}
      disabled={estado === "cargando"}
      title="Descargar la cartera de pólizas en Excel (.xlsx)"
      className={`btn-secondary h-9 ${clase}`}
      aria-live="polite"
    >
      <Icono size={15} aria-hidden="true" className={girar ? "motion-safe:animate-spin" : ""} />
      {label}
    </button>
  );
}
